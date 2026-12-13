# LiteTube

A light, YouTube-style video app for a Chromebook: **https://claudetthesecond.github.io/litetube/**
Install it from Chrome once. It updates itself and works offline.

- **Offline library.** About 5 GB of classic cartoons and Blender open movies, shrunk to 480p.
  They play with no internet.
- **Online extras.** When you have internet, the chips with a globe icon and the search also
  find free-license videos on the [Internet Archive](https://archive.org).
- **No unzipping.** The site plays the videos straight from the downloaded ZIP packs.
- **Resume.** Each video starts again where you stopped.
- **Light.** One HTML file with no framework and no tracking. The grid keeps only the cards
  near the screen in the page and drops the images of cards that scroll away.
  This keeps memory low on a Chromebook, also after thousands of results.
- **Search.** Your saved videos come first. Then archive.org videos with every word in the
  title, most viewed first. Then videos with the words in the description.

All videos are public domain or Creative Commons. Each watch page shows the license and links to the source.

## Set it up on a Chromebook

1. Open **https://claudetthesecond.github.io/litetube/** in Chrome.
2. Install it: click the install icon at the right end of the address bar (or menu > **Cast, save and share > Install page as app**).
   LiteTube then opens like an app, also with no internet.
3. Download the 3 video packs from the [Releases page](https://github.com/ClaudetTheSecond/litetube/releases/latest).
   Leave them in **Downloads**. Do not unzip or move them.
4. In LiteTube, click **Add video packs** and select the 3 ZIP files in Downloads (Ctrl+click to select more than one).

LiteTube plays the videos straight from inside the ZIP files. It remembers the packs.
On a later visit, Chrome can ask for one click ("Turn on saved videos"). Choose
**Allow on every visit** and it does not ask again.

If a pack is missing, its videos play from archive.org when you have internet.

## Updates

LiteTube updates itself. When a new version is on GitHub, the app loads it the next time
it opens with internet. You do not download anything again. New video packs show on the
Releases page, and the app tells you how many videos are not saved yet.

## Use it without internet access to GitHub (optional)

You can also use **Code > Download ZIP**, unzip the packs into a `videos` folder next to
`index.html`, and open `index.html`. This copy does not update itself.

## Keys

- `/` puts the cursor in the search box.
- On the watch page, the normal video keys work: Space, F for full screen, the arrow keys.

## Build the library again (on a PC)

The build needs Python 3.9+ and ffmpeg. No extra packages.

```
python tools/build_library.py select
python tools/build_library.py build
python tools/build_library.py packs
```

- `select` picks the videos and writes `tools/selection.json`. It keeps only free-license
  items, and it removes adult titles, wartime propaganda and racist cartoons with a word list.
- `build` downloads each video, shrinks it to 480p H.264, makes a thumbnail and writes
  `library.js`. It stops at about 5 GB. You can stop and start it again: it keeps finished videos.
- `packs` puts the videos into ZIP packs of at most 1.9 GB in `dist/` for a GitHub Release.

To change the size limit, edit `BUDGET_BYTES` at the top of `tools/build_library.py`.

## Limits

- The word filter for online results is good, but it is not perfect. Archive.org is an
  open library, and some uploads have wrong titles.
- Online videos have the quality that archive.org stores. Some are old and soft.

## Credits

Blender open movies © Blender Foundation, CC BY. Classic cartoons are public domain.
The full list with licenses is in `library.js`.
