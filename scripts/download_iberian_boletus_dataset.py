#!/usr/bin/env python3
"""Download & curate an Iberian Boletus dataset from iNaturalist Research-Grade observations.

Features:
- Prioritizes Iberian & Mediterranean specimens (Spain, Portugal, S France, Italy) so morphology
  matches Iberian pines/oaks/rockroses (especially Boletus aereus & B. pinophilus).
- Deduplicates visually near-identical frames with 64-bit perceptual dHash.
- Splits strictly by iNaturalist `observation_id` so photos of the same specimen never leak
  across train / val / test.
- Also downloads general non-Boletus anchor species to audit catastrophic forgetting.
"""

import argparse
from io import BytesIO
import json
from pathlib import Path
import random
import sys
import time
from typing import Any, Dict, List, Optional, Tuple
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from PIL import Image

try:
    import requests
    from requests.adapters import HTTPAdapter
except ImportError:  # pragma: no cover - fallback when requests is absent
    requests = None  # type: ignore
    HTTPAdapter = None  # type: ignore

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))

from boletus_madrid.vision import (
    IBERIAN_CLASSES,
    RETENTION_ANCHOR_SPECIES,
    compute_dhash,
    group_stratified_split,
    hamming_distance,
)

DEFAULT_OUT_DIR = PROJECT_ROOT / "data" / "raw" / "iberian_boletus_cv"
INAT_TAXA_URL = "https://api.inaturalist.org/v1/taxa"
INAT_OBS_URL = "https://api.inaturalist.org/v1/observations"
# Priority place IDs: Spain (6774), Portugal (7122), France (6753), Italy (6973)
IBERIAN_MED_PLACE_IDS = "6774,7122,6753,6973"
ALLOWED_LICENSES = "cc0,cc-by,cc-by-nc"
USER_AGENT = "BoletariaResearchDatasetCurator/1.1 (+https://boletaria.es)"

_SESSION: Any = None


def _get_session() -> Any:
    """Return a persistent HTTP keep-alive session (avoids per-photo TLS handshakes)."""
    global _SESSION
    if requests is None:
        return None
    if _SESSION is None:
        sess = requests.Session()
        sess.headers.update({
            "User-Agent": USER_AGENT,
            "Accept": "*/*",
            "Connection": "keep-alive",
        })
        if HTTPAdapter is not None:
            adapter = HTTPAdapter(pool_connections=8, pool_maxsize=8)
            sess.mount("https://", adapter)
            sess.mount("http://", adapter)
        _SESSION = sess
    return _SESSION


def _reset_session() -> None:
    """Close and reset pooled connections after repeated TLS/network stalls."""
    global _SESSION
    if _SESSION is not None:
        try:
            _SESSION.close()
        except Exception:
            pass
        _SESSION = None


def _http_get_bytes(
    url: str,
    params: Optional[Dict[str, Any]] = None,
    timeout: int = 35,
    retries: int = 5,
) -> Tuple[int, bytes]:
    sess = _get_session()
    for attempt in range(max(1, int(retries))):
        jitter = random.uniform(0.8, 1.25)
        if sess is not None:
            try:
                # Separate (connect, read) timeouts so TLS handshakes never hang indefinitely
                resp = sess.get(url, params=params, timeout=(15, timeout))
                code = int(resp.status_code)
                if code == 200:
                    return 200, resp.content
                if code == 429 or 500 <= code < 600:
                    retry_after = resp.headers.get("Retry-After")
                    if retry_after and retry_after.isdigit():
                        wait_s = max(5.0, float(retry_after))
                    elif code == 429:
                        wait_s = min(60.0, (12.0 * (1.6 ** attempt)) * jitter)
                    elif code == 503:
                        # S3 Slow Down: give the bucket room to cool down
                        wait_s = min(45.0, (4.0 * (2 ** attempt)) * jitter)
                    else:
                        wait_s = min(30.0, (2.5 * (2 ** attempt)) * jitter)
                    print(f"  [RETRY] HTTP {code} ({url}); esperando {wait_s:.1f}s (intento {attempt + 1}/{retries})...", flush=True)
                    time.sleep(wait_s)
                    continue
                return code, b""
            except Exception as exc:
                wait_s = min(30.0, (3.0 * (2 ** attempt)) * jitter)
                print(f"  [RETRY] Timeout/red ({exc}); reintento {attempt + 1}/{retries} en {wait_s:.1f}s...", flush=True)
                if attempt >= 1:
                    _reset_session()
                    sess = _get_session()
                time.sleep(wait_s)
                continue

        # Fallback without `requests`
        full_url = f"{url}?{urlencode(params)}" if params else url
        req = Request(full_url, headers={"User-Agent": USER_AGENT})
        try:
            with urlopen(req, timeout=timeout) as resp:
                return int(getattr(resp, "status", 200)), resp.read()
        except HTTPError as exc:
            code = int(exc.code)
            if code == 429 or 500 <= code < 600:
                wait_s = (12.0 if code == 429 else 4.0 * (2 ** attempt)) * jitter
                print(f"  [RETRY] HTTP {code} ({url}); esperando {wait_s:.1f}s...", flush=True)
                time.sleep(wait_s)
                continue
            return code, b""
        except (TimeoutError, OSError, URLError) as exc:
            wait_s = (3.0 * (2 ** attempt)) * jitter
            print(f"  [RETRY] Timeout/red ({exc}); reintento {attempt + 1}/{retries} en {wait_s:.1f}s...", flush=True)
            time.sleep(wait_s)
    return 0, b""


def _http_get_json(url: str, params: Optional[Dict[str, Any]] = None, timeout: int = 45) -> Tuple[int, Dict[str, Any]]:
    status, body = _http_get_bytes(url, params=params, timeout=timeout, retries=4)
    if status != 200 or not body:
        return status, {}
    try:
        return status, json.loads(body.decode("utf-8"))
    except ValueError:
        return status, {}


def _resolve_taxon_id(scientific_name: str, cache: Dict[str, int]) -> Optional[int]:
    if scientific_name in cache:
        return cache[scientific_name]
    status, payload = _http_get_json(
        INAT_TAXA_URL,
        params={"q": scientific_name, "rank": "species", "per_page": 10},
        timeout=20,
    )
    if status != 200:
        return None
    results = payload.get("results") or []
    exact = next((t for t in results if str(t.get("name", "")).lower() == scientific_name.lower()), None)
    picked = exact or (results[0] if results else None)
    if picked and picked.get("id"):
        tid = int(picked["id"])
        cache[scientific_name] = tid
        return tid
    return None


def _medium_url(raw_url: str) -> str:
    return raw_url.replace("/square.", "/medium.").replace("/small.", "/medium.").replace("/thumb.", "/medium.")


def _scan_existing_dir(
    target_dir: Path,
    slug: str,
    taxon_default: str,
    existing_records: List[Dict[str, Any]],
) -> List[Dict[str, Any]]:
    """Recover both manifest-tracked and already-downloaded valid JPEGs from disk."""
    by_path: Dict[str, Dict[str, Any]] = {}
    for rec in existing_records:
        p = Path(rec.get("abs_path") or "")
        if p.exists() and p.stat().st_size > 0:
            by_path[str(p.resolve())] = dict(rec)

    if target_dir.exists():
        for jpg in sorted(target_dir.glob("*.jpg")):
            resolved = str(jpg.resolve())
            if jpg.stat().st_size == 0:
                try:
                    jpg.unlink()
                except OSError:
                    pass
                continue
            if resolved in by_path:
                continue
            try:
                with Image.open(jpg) as pil_raw:
                    pil = pil_raw.convert("RGB")
                if min(pil.width, pil.height) < 224:
                    continue
                dh = compute_dhash(pil)
            except Exception:
                try:
                    jpg.unlink()
                except OSError:
                    pass
                continue
            parts = jpg.stem.split("_", 1)
            obs_id = parts[0] if parts else jpg.stem
            pid = parts[1] if len(parts) > 1 else jpg.stem
            by_path[resolved] = {
                "label": slug,
                "observation_id": obs_id,
                "photo_id": pid,
                "taxon_name": taxon_default,
                "region_pass": "resumed_disk",
                "place_guess": "",
                "license": "",
                "url": "",
                "width": pil.width,
                "height": pil.height,
                "path": str(jpg.relative_to(target_dir.parent.parent)),
                "abs_path": str(jpg),
                "dhash": dh,
            }

    return list(by_path.values())


def _fetch_class_photos(
    slug: str,
    taxon_names: List[str],
    taxon_cache: Dict[str, int],
    target_dir: Path,
    target_count: int,
    existing_records: List[Dict[str, Any]],
    sleep_s: float = 0.35,
    dry_run: bool = False,
) -> List[Dict[str, Any]]:
    target_dir.mkdir(parents=True, exist_ok=True)
    records = _scan_existing_dir(target_dir, slug, taxon_names[0], existing_records)
    seen_hashes: List[int] = [int(r["dhash"]) for r in records if r.get("dhash") is not None]
    seen_photo_ids = {str(r["photo_id"]) for r in records if r.get("photo_id")}

    if len(records) >= target_count:
        return records[:target_count]

    taxon_ids: List[int] = []
    for name in taxon_names:
        tid = _resolve_taxon_id(name, taxon_cache)
        if tid:
            taxon_ids.append(tid)
        time.sleep(0.15)
    if not taxon_ids:
        print(f"  [WARN] No iNaturalist taxon_id found for {slug} ({taxon_names})")
        return records

    taxon_id_param = ",".join(str(t) for t in taxon_ids)
    # Pass 1: Iberian & Mediterranean observations; Pass 2: global fallback if needed
    phases: List[Tuple[str, Optional[str]]] = [
        ("iberia_med", IBERIAN_MED_PLACE_IDS),
        ("global", None),
    ]

    consecutive_errors = 0
    newly_saved = 0
    if len(records) > 0:
        print(f"    [resume] {slug}: {len(records)}/{target_count} ya en disco", flush=True)

    for phase_name, place_ids in phases:
        if len(records) >= target_count:
            break
        per_taxon_page = 1
        max_pages = 8
        while len(records) < target_count and per_taxon_page <= max_pages:
            params: Dict[str, Any] = {
                "taxon_id": taxon_id_param,
                "quality_grade": "research",
                "photos": "true",
                "photo_license": ALLOWED_LICENSES,
                "order_by": "votes",
                "per_page": 100,
                "page": per_taxon_page,
            }
            if place_ids:
                params["place_id"] = place_ids

            status, payload_obs = _http_get_json(INAT_OBS_URL, params=params, timeout=25)
            if status == 429:
                print("  [RATE] iNaturalist 429; sleeping 15s...", flush=True)
                time.sleep(15.0)
                continue
            if status != 200:
                print(f"  [WARN] iNaturalist HTTP {status} on page {per_taxon_page}; stopping phase.", flush=True)
                break
            obs_list = payload_obs.get("results") or []
            if not obs_list:
                break

            for obs in obs_list:
                if len(records) >= target_count:
                    break
                obs_id = str(obs.get("id"))
                place_guess = str(obs.get("place_guess") or "")
                taxon_name = str(((obs.get("taxon") or {}).get("name")) or taxon_names[0])
                photos = obs.get("photos") or []
                # Cap at 2 photos per observation to preserve specimen diversity
                for p in photos[:2]:
                    if len(records) >= target_count:
                        break
                    pid = str(p.get("id") or "")
                    if not pid or pid in seen_photo_ids:
                        continue
                    raw_url = str(p.get("url") or "")
                    if not raw_url:
                        continue
                    img_url = _medium_url(raw_url)
                    if dry_run:
                        seen_photo_ids.add(pid)
                        records.append({
                            "label": slug,
                            "observation_id": obs_id,
                            "photo_id": pid,
                            "taxon_name": taxon_name,
                            "region_pass": phase_name,
                            "place_guess": place_guess,
                            "license": str(p.get("license_code") or ""),
                            "url": img_url,
                            "path": f"images/{slug}/{obs_id}_{pid}.jpg",
                            "abs_path": str(target_dir / f"{obs_id}_{pid}.jpg"),
                            "dhash": len(records),
                        })
                        continue

                    try:
                        img_status, img_bytes = _http_get_bytes(img_url, timeout=25, retries=4)
                        if img_status != 200 or not img_bytes:
                            consecutive_errors += 1
                            if consecutive_errors >= 5:
                                print(
                                    f"  [COOLDOWN] {consecutive_errors} fallos seguidos en S3 ({slug}); pausa 30s y reinicio de sesión...",
                                    flush=True,
                                )
                                _reset_session()
                                time.sleep(30.0)
                                consecutive_errors = 0
                            continue
                        consecutive_errors = 0
                        pil = Image.open(BytesIO(img_bytes)).convert("RGB")
                    except Exception:
                        consecutive_errors += 1
                        continue

                    if min(pil.width, pil.height) < 224:
                        continue

                    dh = compute_dhash(pil)
                    if any(hamming_distance(dh, prev_h) <= 4 for prev_h in seen_hashes):
                        continue

                    fname = f"{obs_id}_{pid}.jpg"
                    out_file = target_dir / fname
                    tmp_file = target_dir / f".{fname}.tmp"
                    pil.save(tmp_file, format="JPEG", quality=92)
                    tmp_file.replace(out_file)
                    seen_hashes.append(dh)
                    seen_photo_ids.add(pid)
                    newly_saved += 1
                    records.append({
                        "label": slug,
                        "observation_id": obs_id,
                        "photo_id": pid,
                        "taxon_name": taxon_name,
                        "region_pass": phase_name,
                        "place_guess": place_guess,
                        "license": str(p.get("license_code") or ""),
                        "url": img_url,
                        "width": pil.width,
                        "height": pil.height,
                        "path": str(out_file.relative_to(target_dir.parent.parent)),
                        "abs_path": str(out_file),
                        "dhash": dh,
                    })
                    if newly_saved % 25 == 0 or len(records) == target_count:
                        print(
                            f"    [progress] {slug}: {len(records)}/{target_count} (+{newly_saved} nuevas, fase={phase_name})",
                            flush=True,
                        )
                    time.sleep(sleep_s)

            per_taxon_page += 1
            time.sleep(sleep_s)

    return records


def main() -> None:
    parser = argparse.ArgumentParser(description="Download Iberian Boletus CV dataset from iNaturalist.")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--max-per-class", type=int, default=0, help="Cap images per class (0 = use class target).")
    parser.add_argument("--sleep", type=float, default=0.45, help="Polite delay between downloads (seconds).")
    parser.add_argument("--no-retention", action="store_true", help="Skip general FungiTastic retention anchor download.")
    parser.add_argument("--dry-run", action="store_true", help="Query iNaturalist metadata without downloading JPEGs.")
    args = parser.parse_args()

    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = out_dir / "manifest.json"
    prev_manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.exists() else {}
    taxon_cache: Dict[str, int] = dict(prev_manifest.get("taxon_cache") or {})

    prev_by_label: Dict[str, List[Dict[str, Any]]] = {}
    for split_name in ("train", "val", "test"):
        for r in (prev_manifest.get("splits") or {}).get(split_name, []):
            rec = dict(r)
            rec["abs_path"] = str(out_dir / rec["path"])
            prev_by_label.setdefault(rec["label"], []).append(rec)

    def _save_manifest() -> Dict[str, Any]:
        clean_all = [{k: v for k, v in rec.items() if k != "abs_path"} for rec in all_records]
        clean_ret = [{k: v for k, v in rec.items() if k != "abs_path"} for rec in retention_records]
        splits_cur = group_stratified_split(clean_all, train_ratio=0.70, val_ratio=0.15, seed=42)
        payload_cur = {
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "dry_run": args.dry_run,
            "classes": IBERIAN_CLASSES,
            "class_summary": class_summary,
            "taxon_cache": taxon_cache,
            "split_counts": {k: len(v) for k, v in splits_cur.items()},
            "splits": splits_cur,
            "retention_anchor": clean_ret,
        }
        tmp_m = manifest_path.with_suffix(".json.tmp")
        tmp_m.write_text(json.dumps(payload_cur, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp_m.replace(manifest_path)
        return payload_cur

    all_records: List[Dict[str, Any]] = []
    retention_records: List[Dict[str, Any]] = []
    class_summary: Dict[str, Any] = {}
    for idx, cls_spec in enumerate(IBERIAN_CLASSES):
        slug = cls_spec["slug"]
        target_n = int(args.max_per_class) if args.max_per_class > 0 else int(cls_spec["target_images"])
        print(f"[{idx + 1}/{len(IBERIAN_CLASSES)}] {cls_spec['scientific_name']} ({slug}) -> target {target_n} imgs...", flush=True)
        recs = _fetch_class_photos(
            slug=slug,
            taxon_names=list(cls_spec["query_taxa"]),
            taxon_cache=taxon_cache,
            target_dir=out_dir / "images" / slug,
            target_count=target_n,
            existing_records=prev_by_label.get(slug, []),
            sleep_s=args.sleep,
            dry_run=args.dry_run,
        )
        all_records.extend(recs)
        iberia_count = sum(1 for r in recs if r.get("region_pass") == "iberia_med")
        class_summary[slug] = {
            "count": len(recs),
            "iberia_med_count": iberia_count,
            "unique_observations": len({r["observation_id"] for r in recs}),
        }
        _save_manifest()
        print(f"    collected {len(recs)} images ({iberia_count} Iberia/Med, {class_summary[slug]['unique_observations']} unique obs)", flush=True)

    if not args.no_retention:
        prev_ret: Dict[str, List[Dict[str, Any]]] = {}
        for r in prev_manifest.get("retention_anchor", []):
            rec = dict(r)
            rec["abs_path"] = str(out_dir / rec["path"])
            prev_ret.setdefault(rec["label"], []).append(rec)
        for sp in RETENTION_ANCHOR_SPECIES:
            slug = sp["slug"]
            r_target = min(int(sp["target_images"]), max(5, int(args.max_per_class) // 4)) if args.max_per_class > 0 else int(sp["target_images"])
            print(f"[Retention] {sp['scientific_name']} -> target {r_target} imgs...")
            recs = _fetch_class_photos(
                slug=slug,
                taxon_names=[sp["scientific_name"]],
                taxon_cache=taxon_cache,
                target_dir=out_dir / "retention" / slug,
                target_count=r_target,
                existing_records=prev_ret.get(slug, []),
                sleep_s=args.sleep,
                dry_run=args.dry_run,
            )
            retention_records.extend(recs)
            _save_manifest()

    payload = _save_manifest()
    print(f"\nManifest saved to {manifest_path}")
    print(f"Split counts: {payload['split_counts']} | Retention anchors: {len(retention_records)}")


if __name__ == "__main__":
    main()
