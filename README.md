# playorbit-web

The public site of PlayOrbit, <https://playorbit.gincol.com>: home, support and privacy policy, in
Spanish, English, French, German, Italian and Brazilian Portuguese. The app and its App Store
listing link to the support and privacy pages, so their addresses never change.

- `src/`: one layout, `site.json` (routes, contact, pictures, the strings of the layout) and every
  page in every language. `free.html` says, once per language, what stays free after the trial.
- `static/`: copied as it is (styles, font, pictures, icons, `CNAME`, the not-found page).
- `python3 build.py` writes the site into `docs/`, which GitHub Pages serves from `main`;
  `docs/` is committed.
- `python3 -m http.server -d docs 8000` to look at it; `scripts/check.sh` before every commit
  (the same check runs on every push and pull request).

The day PlayOrbit is on sale, put its App Store address in `store` of `src/site.json` and build:
the notice becomes a button on every page.

The site loads nothing from other servers: the privacy page says so. The pictures of the games are
the app itself, playing. The font is Nunito, under the licence beside it.
