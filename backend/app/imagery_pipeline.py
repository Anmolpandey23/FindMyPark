"""Bounded raster processing; model outputs are visual candidates, never permissions.

Only trusted operators configure ONNX models on disk. No uploaded executable models.
Earth Search returns public Sentinel COGs. This does not task a satellite.
"""
import base64
import hashlib
import json
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path
from urllib.parse import urlparse
import httpx
import numpy as np
import rasterio
from rasterio.features import shapes
from rasterio.io import MemoryFile
from rasterio.warp import transform_bounds, transform_geom
from rasterio.windows import from_bounds


async def sentinel_scene(bbox, days):
    at = datetime.now(timezone.utc)
    async with httpx.AsyncClient(timeout=25, follow_redirects=False) as client:
        response = await client.post('https://earth-search.aws.element84.com/v1/search', json={
            'collections': ['sentinel-2-l2a'], 'bbox': bbox, 'limit': 10,
            'datetime': f'{(at-timedelta(days=days)).isoformat()}/{at.isoformat()}'})
        response.raise_for_status()
        scenes = response.json().get('features', [])
    # Unknown cloud cover is not silently considered cloud-free.
    scenes = [s for s in scenes if isinstance(s.get('properties', {}).get('eo:cloud_cover'), (float, int))]
    scenes.sort(key=lambda s: (s['properties']['eo:cloud_cover'], s['id']))
    if not scenes:
        raise ValueError('No scenes with cloud metadata were returned for this area and period')
    s = scenes[0]
    p = s['properties']
    url = s.get('assets', {}).get('visual', {}).get('href', '')
    parsed = urlparse(url)
    if parsed.scheme != 'https' or parsed.hostname != 'sentinel-cogs.s3.us-west-2.amazonaws.com' or not parsed.path.endswith('.tif') or parsed.query:
        raise ValueError('Provider returned an unsupported raster asset; no arbitrary URL will be fetched')
    return url, {'id': s['id'], 'provider': 'Earth Search / Copernicus Sentinel-2',
        'acquired_at': p['datetime'], 'ingested_at': at.isoformat(), 'cloud_percentage': p['eo:cloud_cover'],
        'license': 'Copernicus Sentinel Data Legal Notice',
        'license_reference': 'https://sentinels.copernicus.eu/documents/247904/690755/Sentinel_Data_Legal_Notice',
        'raw_reference': url, 'catalogue_reference': 'https://earth-search.aws.element84.com/v1',
        'requested_bbox': bbox}


def model_configuration():
    path = os.getenv('SEGMENTATION_MANIFEST')
    if not path:
        return None
    manifest_path = Path(path).resolve(strict=True)
    config = json.loads(manifest_path.read_text())
    required = ['version', 'architecture', 'license', 'evaluation_reference', 'sha256', 'weights', 'resolution_min_m', 'resolution_max_m', 'pixel_scale', 'threshold']
    if any(not config.get(k) for k in required):
        raise ValueError('Model manifest is missing provenance, evaluation or inference parameters')
    if config['architecture'] not in ['U-Net', 'DeepLabV3+', 'SegFormer', 'YOLO-seg']:
        raise ValueError('Unsupported model architecture')
    weights = (manifest_path.parent / config['weights']).resolve(strict=True)
    if weights.stat().st_size > 512*1024*1024 or hashlib.sha256(weights.read_bytes()).hexdigest() != config['sha256']:
        raise ValueError('Model checksum mismatch or weights too large')
    config['weights_path'] = str(weights)
    if not 0 < config['threshold'] < 1 or config['pixel_scale'] <= 0:
        raise ValueError('Invalid model scaling or probability threshold')
    return config


def infer(rgb, config):
    """Exported model contract: float NCHW RGB -> N1HW parking probabilities.
    Architecture-specific postprocessing must be included in the ONNX export.
    This contract does not assert that supplied model metrics are independently verified.
    """
    import onnxruntime as ort
    options = ort.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(config['weights_path'], sess_options=options, providers=['CPUExecutionProvider'])
    inputs = session.get_inputs()
    if len(inputs) != 1:
        raise ValueError('Segmentation model must have one RGB input')
    x = rgb.astype('float32') / config['pixel_scale']
    mean = np.asarray(config.get('mean', [0, 0, 0]), dtype='float32')[:, None, None]
    std = np.asarray(config.get('std', [1, 1, 1]), dtype='float32')[:, None, None]
    if mean.shape != (3, 1, 1) or std.shape != (3, 1, 1) or np.any(std <= 0):
        raise ValueError('Invalid RGB normalization')
    result = session.run(None, {inputs[0].name: ((x-mean)/std)[None]})[0]
    if result.shape != (1, 1, rgb.shape[1], rgb.shape[2]):
        raise ValueError('Model must output N1HW probabilities at the input resolution')
    result = result[0, 0]
    if not np.isfinite(result).all() or np.any(result < 0) or np.any(result > 1):
        raise ValueError('Invalid segmentation probabilities')
    return result


def polygonize(probabilities, valid, transform, crs, threshold):
    mask = ((probabilities >= threshold) & valid).astype('uint8')
    results = []
    for geom, value in shapes(mask, mask=mask.astype(bool), transform=transform):
        if value != 1:
            continue
        if len(results) >= 200:
            raise ValueError('Too many components; refine the AOI or model threshold')
        results.append({'type': 'Feature', 'geometry': transform_geom(crs, 'EPSG:4326', geom, precision=7),
            'properties': {'classification': 'visual_parking_candidate', 'legal_status': 'unverified',
                'pricing': None, 'capacity': None, 'vacancy': None,
                'confidence_kind': 'model output threshold; not calibrated accuracy'}})
    return results


def process_raster(source, metadata, bbox=None):
    if not metadata.get('acquired_at') or not metadata.get('license') or not metadata.get('provider') or not metadata.get('raw_reference'):
        raise ValueError('Acquisition time, provider, raw reference and license are mandatory')
    acquired = datetime.fromisoformat(metadata['acquired_at'].replace('Z', '+00:00'))
    if acquired.tzinfo is None or acquired > datetime.now(timezone.utc):
        raise ValueError('Acquisition timestamp must be timezone-aware and not in the future')
    cloud = metadata.get('cloud_percentage')
    if cloud is None or not 0 <= cloud <= 100:
        raise ValueError('Cloud percentage must be supplied, including zero only when established')
    if cloud > 40:
        return {**metadata, 'status': 'rejected_cloud', 'candidates': [], 'reason': 'Scene cloud cover exceeds 40%; no vacancy inference'}
    with rasterio.Env(GDAL_HTTP_TIMEOUT='20', GDAL_HTTP_MAX_RETRY='1', GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR', CPL_VSIL_CURL_ALLOWED_EXTENSIONS='.tif', GDAL_CACHEMAX=32*1024*1024):
        with rasterio.open(source) as src:
            if src.driver != 'GTiff' or src.count < 3 or not src.crs or src.width*src.height > 200_000_000:
                raise ValueError('Expected a georeferenced RGB GeoTIFF within the pixel limit')
            if not src.crs.is_projected or str(src.crs.linear_units).lower() not in ('metre', 'meter'):
                raise ValueError('A projected CRS in metres is required for trustworthy resolution checks')
            window = None
            if bbox:
                bounds = transform_bounds('EPSG:4326', src.crs, *bbox)
                window = from_bounds(*bounds, transform=src.transform).round_offsets().round_lengths()
                window = window.intersection(rasterio.windows.Window(0, 0, src.width, src.height))
            w, h = (int(window.width), int(window.height)) if window else (src.width, src.height)
            if w < 2 or h < 2 or w*h > 1024*1024:
                raise ValueError('AOI must contain 2–1,048,576 pixels. Select a smaller area; imagery is never upsampled for detection')
            rgb = src.read([1, 2, 3], window=window)
            valid = np.all(src.read_masks([1, 2, 3], window=window) > 0, axis=0) & np.all(np.isfinite(rgb), axis=0)
            if valid.mean() < .8:
                raise ValueError('Less than 80% valid pixels; raster unusable')
            transform = src.window_transform(window) if window else src.transform
            resolution = max(abs(src.res[0]), abs(src.res[1]))
            bounds = rasterio.transform.array_bounds(h, w, transform)
            geographic_bounds = transform_bounds(src.crs, 'EPSG:4326', *bounds)
            # A small display preview, independent of model input scaling.
            preview = np.zeros_like(rgb, dtype='uint8')
            for i in range(3):
                low, high = np.percentile(rgb[i][valid], [1, 99])
                if high > low:
                    preview[i] = np.clip((rgb[i]-low)/(high-low)*255, 0, 255).astype('uint8')
            preview[:, ~valid] = 0
            with MemoryFile() as mem:
                with mem.open(driver='PNG', width=w, height=h, count=3, dtype='uint8', transform=transform) as dst:
                    dst.write(preview)
                preview_data = base64.b64encode(mem.read()).decode()
            result = {**metadata, 'processed_at': datetime.now(timezone.utc).isoformat(),
                'resolution_m': resolution, 'coverage_bbox': list(geographic_bounds), 'valid_fraction': float(valid.mean()),
                'width': w, 'height': h, 'preview_data_url': 'data:image/png;base64,'+preview_data,
                'candidates': [], 'individual_bays_supported': False, 'live_occupancy': False, 'capacity': None}
            if resolution > .5:
                return {**result, 'status': 'broad_area_only', 'model_version': None,
                    'reason': 'Resolution is inadequate for detailed parking detection. Preview and coverage only; no parking or vacancy claimed.'}
            result["bay_candidates"] = marked_bays(preview,valid,transform,src.crs,resolution)
            config = model_configuration()
            if not config:
                return {**result, 'status': 'blocked_missing_model', 'model_version': None,
                    'reason': 'No licensed evaluated segmentation model configured. No candidates fabricated.'}
            if not config['resolution_min_m'] <= resolution <= config['resolution_max_m']:
                raise ValueError('Raster resolution is outside the model validation domain')
            probabilities = infer(rgb, config)
            return {**result, 'status': 'processed_visual_candidates', 'model_version': config['version'],
                'model_architecture': config['architecture'], 'model_license': config['license'],
                'evaluation_reference': config['evaluation_reference'], 'validation_status': 'operator supplied; independent field validation still required',
                'candidates': polygonize(probabilities, valid, transform, src.crs, config['threshold']),
                'reason': 'Visual candidates only. No legal status, tariff, verified capacity or current vacancy inferred.'}


def marked_bays(rgb, valid, transform, crs, resolution):
    """Review-only rectangles between repeated bright divider lines aligned with raster axes."""
    if not .02 <= resolution <= .15:
        return []
    gray = rgb.astype('float32').mean(axis=0)
    features = []
    for swap in (False, True):
        image, mask = (gray.T, valid.T) if swap else (gray, valid)
        step = abs(transform.a if swap else transform.e)
        cross = abs(transform.e if swap else transform.a)
        if min(step,cross)<.02 or transform.b or transform.d:
            continue
        gap = max(2,round(.35/cross))
        lines = (image>165) & mask
        for shift in (-gap,gap):
            lines &= (image-np.roll(image,shift,axis=1)>55) & np.roll(mask,shift,axis=1)
        lines[:,:gap]=False
        lines[:,-gap:]=False
        runs = {}
        for x in np.flatnonzero(lines.sum(axis=0)*step>=4):
            edges = np.flatnonzero(np.diff(np.r_[False,lines[:,x],False]))
            for y,end in edges.reshape(-1,2):
                if 4 <= (end-y)*step <= 6.5:
                    runs.setdefault((int(y),int(end)),[]).append(int(x))
        for (y,end),xs in runs.items():
            groups = np.split(xs,np.flatnonzero(np.diff(xs)>1)+1)
            centers = [float(g.mean()+.5) for g in groups if len(g)*cross<=.35]
            ok = [2.1 <= d*cross <= 3.3 for d in np.diff(centers)]
            for i,good in enumerate(ok):
                if not good or not ((i and ok[i-1]) or (i+1<len(ok) and ok[i+1])):
                    continue
                a,b = centers[i:i+2]
                if not mask[y:end,int(a):int(b)+1].all():
                    continue
                ring=[transform*((v,u) if swap else (u,v)) for u,v in [(a,y),(b,y),(b,end),(a,end),(a,y)]]
                geom=transform_geom(crs,'EPSG:4326',dict(type='Polygon',coordinates=[ring]))
                features.append(dict(type='Feature',geometry=geom,properties=dict(
                    method='painted-dividers-v1',legal_status='unverified',vacancy=None,review_required=True)))
                if len(features)>=500:
                    return features
    return features
