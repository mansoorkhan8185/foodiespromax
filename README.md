# Foodies Pro Max (static site)

- `data/blogger-feed.json`  all posts exported from Blogger
- `config.json`             site name, contact email, AdSense client id (ca-pub-...), etc.
- `build.py`                builds `_site/` (run by GitHub Actions on every push)
- `mirror_images.py`        downloads the Blogger images into `images/` (run once)

Build locally: `python3 build.py`
