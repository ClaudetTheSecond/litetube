# LiteTube

A light, YouTube-style video site for a Chromebook. It plays free-license
videos (public domain and Creative Commons) from the
[Internet Archive](https://archive.org). It uses no YouTube links.

- Plain HTML, CSS and JavaScript. No framework, no build step, no tracking.
- The page is about 15 KB. Thumbnails load only when they come on screen.
- The helper picks the smallest MP4 of each video, so playback stays light.

## Files

| File | What it does |
| --- | --- |
| `index.html` | The page frame: header, search box, main area. |
| `style.css` | The dark theme and the layout. |
| `app.js` | The home grid, the search and the watch page. |
| `videos.json` | The list of videos. |
| `tools/add_video.py` | Adds a video from archive.org to `videos.json`. |

## Put the site online with GitHub Pages

1. Make a new repository on GitHub and push these files to it.
2. On GitHub, open **Settings > Pages**.
3. Set **Source** to **Deploy from a branch**, then select `main` and `/ (root)`.
4. Wait about one minute. Then open `https://<your-name>.github.io/<repo-name>/`.

## Add a video

1. Find a video on archive.org that has a public-domain or Creative Commons license.
2. Copy the id from its link. In `https://archive.org/details/ElephantsDream`, the id is `ElephantsDream`.
3. Run the helper (Python 3, no extra packages):

   ```
   python tools/add_video.py ElephantsDream
   ```

4. Commit and push `videos.json`.

The helper refuses an item that has no free license. It skips an id that is
already in the list. Check the `creator` field after you add a video:
a CC BY license requires credit to the creator, and some items have no creator in
their metadata. Type the name into `videos.json` if it is empty.

## Test on your computer

The page reads `videos.json` with `fetch`, so it does not work when you
open `index.html` as a file. Start a small local server in this folder:

```
python -m http.server 8000
```

Then open <http://localhost:8000>.

## Credits

The sample videos and their licenses are on each watch page. Examples:
*Big Buck Bunny*, *Sintel* (Blender Foundation, CC BY 3.0) and
*Elephants Dream* (Orange Open Movie Project, CC BY 3.0).
