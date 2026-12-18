# Deploy this app — get a public link (Streamlit Community Cloud, free)

This folder is deployment-ready: pinned `requirements.txt`, a light theme in
`.streamlit/config.toml`, and a `.gitignore`. No secrets or API keys are needed —
the app reads only the CSV files in `data/`.

## Steps (about 10 minutes)

1. Create a free GitHub account if you do not have one (github.com).
2. Create a new **public** repository, for example `sip-intelligence`.
   A public repository makes the deployed app public, which is what you want
   for a portfolio link. (The code and the public AMFI data in `data/` will be
   visible — that is fine, there is nothing private in this project.)
3. Upload **the contents of this folder** to the repository (GitHub's
   "uploading an existing file" page works — drag everything in, keeping the
   folder structure: `app.py` and `requirements.txt` must sit at the top level).
4. Go to **share.streamlit.io** and sign in with GitHub. Connect your GitHub
   account when asked.
5. Click **Create app**, choose your repository, branch `main`, and main file
   path `app.py`.
6. In **Advanced settings**, choose Python **3.12**.
7. Optionally set a custom subdomain, for example `sip-intelligence`, so your
   link reads `sip-intelligence.streamlit.app`.
8. Click **Deploy**. The first build takes a few minutes. When it finishes,
   open the link on your phone to confirm it loads outside your laptop.

## Good to know

- The app **sleeps after 12 hours without a visitor** on the free tier. The
  first visitor after that clicks once to wake it and waits a few seconds.
  Open your own link once before an interview or application deadline.
- Every push to the GitHub repository redeploys the app automatically, so
  updating data later is just: edit the CSV, push, done.
- Before sharing the link widely, finish the AMFI verification in the
  Go-Live Pack guide (verify the 4 starter rows and add peer AUM rows), so
  Page 2 shows charts and Page 4 shows no VERIFY warnings.

## Run locally instead

```
pip install -r requirements.txt
python -m unittest discover -s tests -v
streamlit run app.py
```
