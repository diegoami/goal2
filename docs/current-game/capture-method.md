# Reproducing the redesigned-window captures

[designed: T262] The reviewed application is `goal2/ui` at
[`55e437ef`](https://github.com/diegoami/goal2/tree/55e437ef8360e21affd80dc9e524915dbbaa3828).
[redesigned-manual.py](../../tools/desktop-ui/redesigned-manual.py) drives the Qt window with key
events. It supplies the import chooser with a temporary source folder containing the verified
window manifest. The match uses the ordinary PyPy worker. The driver waits for a painted sample,
makes a confirmed substitution, and compares the reopened career with the saved view before
capturing the next fixture.

The runner is delivered with this manual. Run it on the manual's branch, which adds capture and
documentation files to the pinned application:

```sh
source .cache/cloud.env
python tools/desktop-ui/redesigned-manual.py --out /tmp/goal2-manual-linux
```

[designed: T262] On Windows, run the same tool in the [prepared runtime](../cloud.md) or an
environment with the desktop extra. Setup and management are sufficient for the native Windows
images in this manual:

```powershell
python tools/desktop-ui/redesigned-manual.py --platform windows --setup-only --out manual-windows
```

Supply `--cache DIR` if the verified files live outside the checkout's `.cache`.
Use a fresh output directory for each run. The two title-to-desk sequences use the same country,
manager and starting year. After setup, the Linux run continues through the watched match, saves,
quit and reopen. The [review gallery](../design/ui-2026-11/review-862/README.md) provides native
Windows match examples, including the pitch, match stops and Bench variants.

[confirmed: T262 capture] The runner requests 1440×1080 and grabs the actual Qt window. Each row of
[image-provenance.tsv](image-provenance.tsv) identifies the image, Qt platform, action and PNG
SHA-256. Use the 15 Windows setup and management rows and the 21 Linux match and return rows.
Copy each PNG with its provenance row and keep the relative paths. The capture checks the visible
layout, including the opaque match stop where it covers the underlying key controls. Data and
session files stay in the temporary folder.

```sh
python3 docs/current-game/check_manual.py
python3 docs/current-game/desktop-v0.1/check_manual.py
```

[designed: T262] The checker verifies the PNG hashes and chapter references for all captured screens.
The historical [v0.1 method](desktop-v0.1/capture-method.md) documents its own 60 images.
