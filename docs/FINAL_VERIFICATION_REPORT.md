# RAHYX-6G final verification report (2026-12-04)

RAHYX-6G is a **6G-inspired software simulation framework**. It is not a standards-compliant or hardware-validated
6G implementation. Nothing was committed, pushed or reset.

## 1. Audit checklist and disposition
| Pri | Finding | Disposition |
|---|---|---|
| P0 | `backend/venv` lacked `pytest`/`httpx`, so `run_tests.ps1` failed | Fixed: installed from `requirements-dev.txt` |
| P1 | JPEG-90 characterisation test flaky (~8%) | Reproduced (3/40 covers recover; salt/IV random). Test rewritten to a bounded rate over 20 covers. Not a product defect; documented limitation |
| P1 | Fresh-venv install unverified | Verified: new venv, `pip install -r requirements.txt -r requirements-dev.txt`, **64 passed** (resolved torch 2.14.1+cpu; audited was 2.11.0). `requirements-lock.txt` added |
| P1 | Dashboard header showed false status text ("DETECTOR CALIBRATED", "MANET ONLINE", "build 41") | Replaced with accurate text |
| P1 | Docs referenced removed scripts / combined-repo paths | Reproduce sections corrected; `COMMIT_PLAN.md` and one audit line marked historical |
| P1 | Missing architecture / API / reproducibility docs | Added `docs/ARCHITECTURE.md`, `docs/API.md`, `docs/REPRODUCIBILITY.md`, `CHANGELOG.md` |
| P1 | Post-separation SHA-256 not done | Done, section 3 |
| P2 | ML-KEM/liboqs | `oqs` not installed and no ML-KEM code exists in this project; **no PQC claim is made** (README states this). Nothing to fix |
| P2 | Git: shared history, `origin` = pre-separation repo | **Not changed** (needs your decision), section 6 |
| Optional | requirements.txt unpinned | Lock file added instead of editing it |

## 2. Tests
* `python -m pytest` (main venv, final state): **64 passed, 0 failed, 0 skipped, 0 xfail**, 1 third-party deprecation warning (starlette/httpx).
* Same suite in a fresh venv: **64 passed**.
* The suite has no strict xfails. The only characterised limitation is the JPEG-90 test above (passes while recovery <= 8/20).
* Earlier "93 passed, 4 xfailed" belongs to the separate AI Steganography project (not touched).

## 3. SHA-256 verification vs backup (`Rahyx_BACKUP_2026-12-04/AI-Steganography-Project`)
* `results/**` (all 33 files), `configs/rahyx6g_wireless.json`, all six experiment scripts, `modules/rahyx6g` (19 files incl. `sim.py`, `phy/*`), `tests/test_phy.py`, `tests/test_rahyx6g.py`, docs/manuscript/audit/LICENSE: **identical**.
* Intentionally different: `pipeline.py` (imports local `stego_payload` adapter), `backend/api.py`, `tests/{conftest,test_api,test_pipeline_e2e}.py`, requirements, README/.env.example, 6G docs, frontend files (standalone-separation edits).
* Adapter assets: 4 checkpoints (`best_*`, `robust_w50_*_epoch4`) and all 1000 covers (9001-10000) hash-identical to the originals.

* Original (`C:\My works\Rahyx`) and backup: this pass only read them. Checked against the pre-separation manifest (`Rahyx_BACKUP_2026-12-04_manifests/src_manifest_before.tsv`, 91,156 files): both trees have exactly the same file set and file sizes (0 missing, 0 extra, 0 size differences). This is a path+size check, not a re-hash of all 91k files; the earlier separation report records whole-tree SHA-256 manifests as identical.

## 4. Backend / frontend / experiments
* API on :8001: `/api/health`, `/api/sim/{scenarios,run,results}`, `/api/phy/{linkbudget,pattern,ris,mobility,results}` all returned 200 with correct payloads; invalid inputs returned 400.
* Frontend on :8081 against the live API: `/wireless`, `/routing` (executed simulation, topology rendered), `/research` rendered real data, **no console errors**; `tsc --noEmit` clean; `vite build` succeeded.
* Reproduction: `run_rahyx6g_experiments.py --seeds 2 --messages 16 --out <scratch>` reproduced **1280/1280 rows of seeds 0-1 bit-identically** to `results/rahyx6g/raw_messages.csv`. Saved results were not overwritten. The wireless and twin experiments were not re-run (cost); they use the same seeded machinery.

## 5. Known limitations (see also `docs/RAHYX6G*.md`)
* Simplified simulation: 2-D geometry, no MAC contention/scheduling, idealised control plane, simplified RIS far-field model, i.i.d. errors within an SINR draw, no LDPC/Polar, no ns-3 or hardware validation.
* Trust-aware routing ignores congestion and avoids grey holes without flagging them; the 3 s trend predictor is less accurate than persistence.
* Stego payload: encrypted ~90 B body recovers after JPEG-90 only ~8% of the time (3/40 here; 11/150 and 17/150 earlier); detectability AUC 1.0; robust checkpoint was selected after seeing test-split results. Adapter is an optional workload, not part of the wireless claims.
* Encrypted payload bit patterns are not seeded (Fernet salt/IV); network-level results do not depend on them.
* ML-KEM/PQC: not implemented, not claimed.
* The API has no authentication and open CORS (local research use only).
* `*.pth` is git-ignored, so adapter checkpoints are untracked; back them up.

## 6. Remaining items needing your decision
1. Git: `origin` is `https://github.com/thevijaykgupta/rahyx.git` with the pre-separation history; all work is uncommitted on `research/rahyx6g-final`. Recommended: create a new remote for this project, then commit in groups (see `COMMIT_PLAN.md` for the historical grouping); decide whether the 1000 covers (~250 MB) are committed or ignored.
2. The venv launcher exes carry a stale path; always use `python -m ...` / the provided `.ps1` scripts (or rebuild the venv with the README steps).

## 7. Final manual verification steps
```powershell
cd "C:\My works\RAHYX - 6G"
.\run_tests.ps1                       # expect 64 passed (~2-4 min)
.\start_backend.ps1                   # http://127.0.0.1:8001/api/health  ->  status ok
.\start_frontend.ps1                  # http://localhost:8081/wireless, /routing, /research
python scripts\run_rahyx6g_experiments.py --seeds 2 --messages 16 --out scratch\check   # compare raw_messages.csv with results\rahyx6g for seeds 0-1
```
