"""Synthetic rasters test software only; these are not model accuracy evaluations."""
from datetime import datetime, timezone
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin
from app import imagery_pipeline as pipeline


def raster(tmp_path, resolution=10, valid=True):
    path = tmp_path / 'SIMULATED.tif'
    data = np.arange(3*16*16, dtype='uint16').reshape(3,16,16)
    if not valid:
        data[:] = 0
    with rasterio.open(path, 'w', driver='GTiff', width=16, height=16, count=3, dtype='uint16', crs='EPSG:32644', transform=from_origin(300000, 2300000, resolution, resolution), nodata=0) as dst:
        dst.write(data)
    return str(path)


def metadata():
    return {'provider': 'SIMULATED TEST', 'raw_reference': 'SIMULATED in-memory fixture', 'license': 'test fixture', 'acquired_at': datetime.now(timezone.utc).isoformat(), 'cloud_percentage': 0}


def test_coarse_pixels_never_call_detailed_model(tmp_path, monkeypatch):
    monkeypatch.setattr(pipeline, 'infer', lambda *args: pytest.fail('Coarse imagery reached bay inference'))
    result = pipeline.process_raster(raster(tmp_path), metadata())
    assert result['status'] == 'broad_area_only'
    assert result['resolution_m'] == 10
    assert result['candidates'] == [] and result['capacity'] is None
    assert result['acquired_at'] and result['license'] == 'test fixture'
    assert result['preview_data_url'].startswith('data:image/png;base64,')


def test_fine_resolution_without_model_does_not_invent_detection(tmp_path, monkeypatch):
    monkeypatch.delenv('SEGMENTATION_MANIFEST', raising=False)
    result = pipeline.process_raster(raster(tmp_path, .3), metadata())
    assert result['status'] == 'blocked_missing_model'
    assert not result['candidates'] and result['live_occupancy'] is False


def test_cloud_nodata_future_and_missing_provenance_rejected(tmp_path):
    path = raster(tmp_path)
    assert pipeline.process_raster(path, {**metadata(), 'cloud_percentage': 80})['status'] == 'rejected_cloud'
    for meta in [{**metadata(), 'license': ''}, {**metadata(), 'cloud_percentage': None}, {**metadata(), 'acquired_at': '2999-01-01T00:00:00Z'}]:
        with pytest.raises(ValueError):
            pipeline.process_raster(path, meta)
    with pytest.raises(ValueError, match='valid pixels'):
        pipeline.process_raster(raster(tmp_path, valid=False), metadata())


def test_candidate_polygons_are_georeferenced_and_never_approved():
    mask = np.zeros((8,8), dtype='float32')
    mask[2:6,2:6] = .8
    candidates = pipeline.polygonize(mask, np.ones_like(mask, dtype=bool), from_origin(300000,2300000,.3,.3), 'EPSG:32644', .7)
    assert len(candidates) == 1
    c = candidates[0]
    assert c['geometry']['type'] == 'Polygon'
    assert 78 < c['geometry']['coordinates'][0][0][0] < 81
    assert c['properties']['legal_status'] == 'unverified'
    assert c['properties']['vacancy'] is None and c['properties']['pricing'] is None


def test_imagery_admin_routes_require_permissions(client):
    assert client.post('/api/v1/imagery/process', json={'bbox':[79.08,21.14,79.09,21.15],'days':30}).status_code == 401
    assert client.get('/api/v1/imagery/candidates').status_code == 401
    assert client.get('/api/v1/imagery/jobs').status_code == 401


def test_provider_failure_is_persisted_not_fabricated(client,monkeypatch):
    from test_safety import register
    register(client,administrator=True)
    async def unavailable(*args):
        raise ValueError('SIMULATED provider failure')
    monkeypatch.setattr(pipeline,'sentinel_scene',unavailable)
    response=client.post('/api/v1/imagery/process',json={'bbox':[79.08,21.14,79.09,21.15],'days':30})
    assert response.status_code==201
    job=response.json()
    assert job['status']=='failed'
    stored=client.get('/api/v1/imagery/jobs/'+job['id']).json()
    assert stored['status']=='failed'
    assert 'candidates' not in stored['result']
    assert client.get('/api/v1/imagery/candidates').json()['features']==[]


def test_painted_rows_only_for_review(tmp_path):
    data=np.full((3,80,100),30,dtype='uint8')
    data[:,10:60,[12,37,62,87]]=245
    path=tmp_path/'lines.tif'
    with rasterio.open(path,'w',driver='GTiff',width=100,height=80,count=3,dtype='uint8',crs='EPSG:32644',transform=from_origin(300000,2300000,.1,.1)) as dst:
        dst.write(data)
    result=pipeline.process_raster(str(path),metadata())
    assert len(result['bay_candidates'])==3
    assert result['bay_candidates'][0]['properties']['vacancy'] is None
    assert result['capacity'] is None and not result['live_occupancy']
