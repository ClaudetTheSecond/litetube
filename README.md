# LiteTube

A light, YouTube-style video site for a Chromebook. It needs no install and no server.
Open `index.html` and it works.

- **Offline library.** About 5 GB of classic cartoons and Blender open movies, shrunk to 480p.
  They play with no internet.
- **Online extras.** When you have internet, the chips with a globe icon and the search also
  find free-license videos on the [Internet Archive](https://archive.org).
- **Light.** One HTML file with no framework and no tracking. The grid keeps only the cards
  near the screen in the page and drops the images of cards that scroll away.
  This keeps memory low on a Chromebook, also after thousands of results.
- **Search.** Your saved videos come first. Then archive.org videos with every word in the
  title, most viewed first. Then videos with the words in the description.

All videos are public domain or Creative Commons. Each watch page shows the license and links to the source.

## Set it up on a Chromebook

1. On this repo's page, click **Code > Download ZIP**.
2. Open **Files**, open **Downloads**, and double-click the ZIP. Copy the `litetube-main` folder into **My files**.
3. Open the **Releases** page of this repo. Download `litetube-videos-1.zip`, `litetube-videos-2.zip` and the other packs.
4. Open each pack and copy its `videos` folder into `litetube-main`. When Files asks, merge the folders.
5. Double-click `litetube-main/index.html`. Chrome opens LiteTube.

The folder must look like this:

```
litetube-main/
  index.html
  library.js
  thumbs/   (one picture per video)
  videos/   (the MP4 files from the packs)
```

If you skip a pack, LiteTube still lists its videos. With internet, it plays them from archive.org.

Tip: bookmark the page in Chrome (Ctrl+D), so you can open it again with one click.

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
