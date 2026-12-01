PIM helper for the Shot-list Generator
======================================
Runs on each user's PC. The Vercel site talks to it at http://localhost:8765.

Setup (new PC)
  1. Copy this pim_helper folder somewhere you can write to, e.g. C:\PIM_Helper.
  2. Double-click start_pim_helper.bat.
     The first run installs everything automatically (no admin rights needed):
       - Python 3.12 (private per-user copy) if no Python is found
       - a private environment (.venv) inside this folder
       - Playwright
     It takes a few minutes once. Later runs start in seconds.
  Microsoft Edge must be installed (it is on Windows by default).

Each time
  1. Double-click start_pim_helper.bat and keep the window open.
  2. Open the Shot-list Generator -> Step 1 ->
     "Or export it from inRiver with the PIM helper".
  3. It shows "PIM helper: connected". Type the Series # (e.g. B1010) -> Export.
  4. Edge opens on your PC. Sign in to inRiver if asked (first time only).
  5. When the export finishes, the sheet loads into Step 1 automatically.
     A copy is also saved to Downloads\B1010_PIM.xlsx.

To reset the setup, delete the .venv folder and run the .bat again.

Custom domain (not *.vercel.app)? Add it to EXTRA_ALLOWED_ORIGINS in
pim_local_server.py.
