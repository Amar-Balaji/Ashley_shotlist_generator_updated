PIM helper for the Shot-list Generator
======================================
Runs on each user's PC. The Vercel site talks to it at http://localhost:8765.

One time per PC
  - Install Python 3.10+ (tick "Add python.exe to PATH").
  - Copy this pim_helper folder anywhere, e.g. C:\PIM_Helper.

Each time
  1. Double-click start_pim_helper.bat and keep the window open.
  2. Open the Shot-list Generator -> Step 1 ->
     "Or export it from inRiver with the PIM helper".
  3. It shows "PIM helper: connected". Type the Series # (e.g. B1010) -> Export.
  4. Edge opens on your PC. Sign in to inRiver if asked (first time only).
  5. When the export finishes, the sheet loads into Step 1 automatically and
     the series is detected. A copy is also saved to Downloads\B1010_PIM.xlsx.

Custom domain (not *.vercel.app)? Add it to EXTRA_ALLOWED_ORIGINS in
pim_local_server.py.
