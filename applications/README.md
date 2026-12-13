# Open application and publishing tools

These standalone exports include the SPARE web application, two procedural game-art generators and the edition builder used to create EPUB proofs. The source is distributed under Apache License 2.0. Dependencies retain their original licenses. The source inventory in `SOURCE.json` includes the input revision and original and released hashes.

The [game input, menus and saved progress](game-interface/README.md) package supplies Unity controller remapping and directional focus, progress recovery, an editor texture preset, and an Unreal save-profile plugin.

## SPARE web

In `spare-web`, install Node 22.12 or later and run `npm ci`, `npm test` and `npm run build`. Use `npm run dev` to view the personalized-goal and sponsorship application with a blank installation. The default configuration connects to no account. The public shell, local rules and build run without a provider account.

An operator can configure their own Supabase installation using the SQL migration and the commented operator template. Fill in that installation's details in `public/config.json`. The included terms and support screens describe the source prototype. An operator deploying it must supply their own information and verify the behavior they promise. The public source has no application database, user messages, credentials or payment records. The optional `release:check` command expects a configured installation.

## Procedural game art

With Python, Pillow and NumPy installed, run the following in `procedural-art`. The scripts write to the PNG paths you supply. The woven texture uses a fixed random seed, and the fluid atlas builds 64 animation frames with density, lighting, hot-vein and alpha channels.

```sh
python mantle_twill.py mantle.png
python fluid_atlas.py clouds.png
```

## EPUB editions

With Python 3.11 or later and Pandoc on your path, run the following in `epub`:

```sh
python build_books.py --manifest example/manifest.json --out dist
```

The manifest names a Markdown edition and an SVG cover. Each output is checked as an EPUB ZIP with navigation, a cover and the EPUB mimetype. For optional anchor rows, provide `--source-repo` and the exact Git blob in `sourceBlob` to append a pinned source text. Use manifests and source manuscripts under your control. Set the optional `BOOK_INTERNAL_URL_PREFIX` environment variable to remove site-local navigation links while retaining visible words and citations.
