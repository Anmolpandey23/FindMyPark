"""Trusted operator CLI for licensed local RGB GeoTIFFs, not a file-upload API."""
import argparse
import hashlib
import json
from pathlib import Path
from .imagery_pipeline import process_raster


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raster', required=True)
    p.add_argument('--metadata', required=True, help='JSON: provider, acquired_at, license, cloud_percentage, raw_reference')
    p.add_argument('--output', required=True)
    p.add_argument('--admin-email', help='Persist result for an existing administrator; local trusted operator only')
    args = p.parse_args()
    raster = Path(args.raster).resolve(strict=True)
    if raster.suffix.lower() not in ('.tif', '.tiff') or raster.stat().st_size > 128*1024*1024:
        p.error('Use a local GeoTIFF at most 128 MB')
    metadata = json.loads(Path(args.metadata).read_text())
    metadata['sha256'] = hashlib.sha256(raster.read_bytes()).hexdigest()
    result = process_raster(str(raster), metadata)
    if args.admin_email:
        from sqlalchemy import select
        from .db import SessionLocal, User, ImageryJob, now
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.email == args.admin_email, User.admin.is_(True)))
            if not user:
                p.error('Existing administrator required to persist a processing job')
            db.add(ImageryJob(actor=user.id, status=result['status'], created_at=now().isoformat(), result=result))
            db.commit()
    Path(args.output).write_text(json.dumps(result, allow_nan=False))
    print(json.dumps({'status': result['status'], 'candidate_count': len(result['candidates']), 'output': args.output}))


if __name__ == '__main__':
    main()
