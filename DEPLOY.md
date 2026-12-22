# Publish StockLab

The [public dashboard](https://stocklab-mg-2a7e6.fluffypaver5.chatgpt.site) runs in the browser. The Python service is separate and stays local by default.

## From a clean checkout

1. Run `python setup_assets.py` to download and verify the model and browser files.
2. To refresh the browser build after editing the app, install the Python requirements and run `python build_browser.py`.
3. For a manual static deployment, upload the contents of `dist/` only. Keep the directory structure intact.

For Vercel, import the repository root with the Other preset. The included configuration restores assets with Python 3 and publishes `dist/`. Leave the build settings at their repository defaults.

Test Policy replay and the ledger in a private window before sharing a new URL. For a voice call, use a domain-restricted public key and an assistant ID. See [voice setup](VOICE.md).
