# Task 2: Reproducible Release Build

**Result: upload 2 (the CI build) is the one running on prod-api-01.**

## 1. The story

Two different files named `kathavan-api-2.14.0.tar.gz` were uploaded: one from a developer's laptop (18:44) and one from CI (18:51). Staging showed `"debug": true` and production showed `false`.

## 2. Compare the two uploads

Unpack each file into its own folder, then compare:

```bash
mkdir -p u1 u2
tar -xzf evidence/upload-1/kathavan-api-2.14.0.tar.gz -C u1
tar -xzf evidence/upload-2/kathavan-api-2.14.0.tar.gz -C u2
diff -rq u1 u2
python repo/tools/inspect_artifact.py --diff evidence/upload-1/kathavan-api-2.14.0.tar.gz evidence/upload-2/kathavan-api-2.14.0.tar.gz
```

| | SHA-256 of the archive |
|---|---|
| upload-1 | `a24028e9b1588e15362e6880b4878a250357be8dc64ea23181ac9b547e326735` |
| upload-2 | `607c90e4d0dad15c25f5fe59b4458882531de9507f266d3e0b1896a15089848f` |

Upload 2 has 31 files. All 31 are also in upload 1:

| Files | Difference |
|---|---|
| 3 PNG icons | identical |
| 20 text files (code, templates, CSS, JS, JSON, docs) | only line endings: CRLF in upload 1, LF in upload 2 |
| `BUILD-INFO.json` | builder, build ID, time, Python version, source folder |
| `MANIFEST.json` | the listed file hashes |
| 6 `__pycache__/*.pyc` files | compiled Python differs |

Only upload 1 has `config/local-overrides.json` and `tests/__pycache__/test_app.cpython-310.pyc`. The tar headers also differ (file order, modification time, permissions, owner), as does the gzip header time.

## 3. Which upload is live

```bash
python repo/tools/inspect_artifact.py evidence/upload-1/kathavan-api-2.14.0.tar.gz --against evidence/prod-api-01_release-2.14.0.sha256
python repo/tools/inspect_artifact.py evidence/upload-2/kathavan-api-2.14.0.tar.gz --against evidence/prod-api-01_release-2.14.0.sha256
```

| | same hash | different hash | only in archive | only on server |
|---|---|---|---|---|
| upload-1 | 3 | 28 | 2 | 1 |
| upload-2 | **31** | **0** | **0** | 1 |

The one file only on the server is `.deployed`. It is in neither upload, so it was most likely written by the deploy step. The tool prints `NO MATCH` for upload 2 only because of this file.

Two more checks agree:

- `BUILD-INFO.json` in upload 2 says `ci@build-runner-02`, and its hash matches the server's copy. Upload 1 says `lipsa@LAPTOP-K7Q2M`.
- Upload 1 contains `config/local-overrides.json` with `"debug": true`, which `kathavan_api/config.py` reads. That explains staging. The server list has no such file.

## 4. Build twice (unchanged build.py)

```bash
cd repo
python build.py
python build.py
```
```text
built dist/kathavan-api-2.15.0.tar.gz
sha256 38f9dc37d7e468201c1a0224f73d7be043d076cf36e86c63456740c64c2aded7
built dist/kathavan-api-2.15.0.tar.gz
sha256 2d61aa891a6ba5f1ac76996be40f69b29d10d5936c960fa9efafc7d08d9511d3
```
The fingerprints are **not** the same.

```text
A  before1.tgz
   sha256 38f9dc37d7e468201c1a0224f73d7be043d076cf36e86c63456740c64c2aded7
B  before2.tgz
   sha256 2d61aa891a6ba5f1ac76996be40f69b29d10d5936c960fa9efafc7d08d9511d3
RESULT: DIFFERENT
  - gzip header mtime: 1798055978 (2026-12-23 19:59:38 UTC) vs 1798055980 (2026-12-23 19:59:40 UTC)
  - member order differs: position 1 is kathavan-api-2.15.0/src/kathavan_api/config.py in A but kathavan-api-2.15.0/tools/inspect_artifact.py in B
  - mtime differs in 7 of 38 common members, e.g. kathavan-api-2.15.0/src/kathavan_api/static/player.css: 2026-12-23 19:59:38 UTC vs 2026-12-23 19:59:40 UTC (fractional seconds are also stored in PAX 'mtime' records)
  - content differs in 2 of 38 common members:
    kathavan-api-2.15.0/BUILD-INFO.json: JSON keys with different values: build_id, built_at
    kathavan-api-2.15.0/MANIFEST.json: same JSON data, different formatting
```

## 5. One cause removed: file order

`collect_files()` returned a Python `set`. The order of strings in a set can change each time Python starts, so the files went into the archive and `MANIFEST.json` in a different order. The fix is to return a sorted list:

```diff
--- a/build.py
+++ b/build.py
@@ -49,7 +49,8 @@
         dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
         for name in filenames:
             found.add(os.path.relpath(os.path.join(dirpath, name), ROOT))
-    return found
+    # Sorted so the order is the same on every run and operating system.
+    return sorted(found, key=lambda rel: rel.replace(os.sep, "/"))
 
 
 def stage(files):
```

After the fix, built twice again:

```text
built dist/kathavan-api-2.15.0.tar.gz
sha256 a9a367be7a245efcda67fa55a3a9bdaa6579c37677cef90e4f9f0db0d48952ae
built dist/kathavan-api-2.15.0.tar.gz
sha256 b0f95f2f1327b47fb32c2e33eb648cdb49f50a4490a8e2ddc23559153c3c5ebe
```
```text
A  after1.tgz
   sha256 a9a367be7a245efcda67fa55a3a9bdaa6579c37677cef90e4f9f0db0d48952ae
B  after2.tgz
   sha256 b0f95f2f1327b47fb32c2e33eb648cdb49f50a4490a8e2ddc23559153c3c5ebe
RESULT: DIFFERENT
  - gzip header mtime: 1798055983 (2026-12-23 19:59:43 UTC) vs 1798055985 (2026-12-23 19:59:45 UTC)
  - mtime differs in 7 of 38 common members, e.g. kathavan-api-2.15.0/src/kathavan_api/static/player.css: 2026-12-23 19:59:43 UTC vs 2026-12-23 19:59:45 UTC (fractional seconds are also stored in PAX 'mtime' records)
  - content differs in 1 of 38 common members:
    kathavan-api-2.15.0/BUILD-INFO.json: JSON keys with different values: build_id, built_at
```

The `member order differs` line and the `MANIFEST.json` difference are **gone**.

As a second check, I built five times and printed a short hash of the file-name order each time, using this script (`order.py`, run from `repo/` after each build):

```python
import glob, hashlib, tarfile
names = tarfile.open(glob.glob("dist/*.tar.gz")[0]).getnames()
print(hashlib.sha256("\n".join(names).encode()).hexdigest()[:16])
```

| Build | Before the fix | After the fix |
|---|---|---|
| 1 | `3150887a2b2de386` | `883dd6e3a1b99e23` |
| 2 | `07a5c6ffa2469bd5` | `883dd6e3a1b99e23` |
| 3 | `cc6becb6b036ca61` | `883dd6e3a1b99e23` |
| 4 | `1873f8c5dd95b24b` | `883dd6e3a1b99e23` |
| 5 | `055ddc700b04f3c2` | `883dd6e3a1b99e23` |

The 8 existing unit tests pass with the change.

**Still different:** the whole fingerprint still changes, because of the gzip header time, the modification times of the generated and tidied files, and `built_at` and `build_id` in `BUILD-INFO.json`. This task asked for one cause.

## 6. Explanation

Upload 2, the CI build, is the one running on prod-api-01. I know this because all 31 files in it have the same SHA-256 as the files on the server, while upload 1 matches only 3 of them. The only extra file on the server is `.deployed`, which is in neither upload. Upload 1 came from a Windows laptop with CRLF line endings and also carried a developer settings file that turns on debug mode, which explains what staging showed. Two builds of the same code should be exactly the same so that one published fingerprint can identify a release. Then anyone can rebuild it from the source and check that the server runs that code and nothing else. If every build gives a new fingerprint, a mismatch could mean a real change or only a different time or file order, so it proves nothing.
