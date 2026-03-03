[<img src="https://vercel.com/button" alt="Deploy with Vercel" height="30"/>](https://vercel.com/new/clone?repository-url=https://github.com/dtankdempse/free-iptv-channels/tree/master/node&project-name=multiservice&repo-name=multiservice)
[<img src="https://www.netlify.com/img/deploy/button.svg" alt="Deploy with Netlify" height="30"/>](https://app.netlify.com/start/deploy?repository=https://github.com/dtankdempse/free-iptv-channels)
[<img src="https://www.herokucdn.com/deploy/button.svg" alt="Deploy to Heroku" height="30"/>](https://heroku.com/deploy?template=https://github.com/dtankdempse/free-iptv-channels)
[<img src="https://render.com/images/deploy-to-render-button.svg" alt="Deploy to Render" height="30"/>](https://render.com/deploy?repo=https://github.com/dtankdempse/free-iptv-channels)
[<img src="https://i.imgur.com/fjfgTSm.jpeg" alt="Deploy to Fly.io" height="30"/>](https://fly.io/launch?source=https://github.com/dtankdempse/free-iptv-channels)
[<img src="https://oneclick.amplifyapp.com/button.svg" alt="Deploy to AWS Amplify" height="30"/>](https://console.aws.amazon.com/amplify/home#/deploy?repo=https://github.com/dtankdempse/free-iptv-channels)

# Pluto, Samsung, Stirr, Tubi, Plex, PBS and Roku Playlist (M3U8)

This script generates an m3u8 playlist from the channels provided by services such as Pluto, Samsung, Stirr, Plex, PBS, and Roku. It is based on the original script created by matthuisman, which can be found at [matthuisman's GitHub repository](https://github.com/matthuisman/i.mjh.nz).

### Script Access URL

Use the following URL to access the hosted script. Replace the `ADD_REGION` and `ADD_SERVICE` placeholders with your desired values.

`https://tinyurl.com/multiservice21?region=ADD_REGION&service=ADD_SERVICE`

After customizing the URL by replacing the ADD_REGION and ADD_SERVICE placeholders with your desired region and service (e.g., us for the US region and Pluto for the service), copy the complete URL and paste it into the "Add Playlist" or "M3U8 URL" section of your IPTV application. Once added, the app will load both the channels and the guide information

**⚠️ Please note:** It is recommended to add the Google Apps Script to your own Google account or deploy the script to one of the other services, rather than relying on this publicly shared URL long-term.

### Available Service Parameter Values

Choose one of the following services to include in the `service` parameter:

- Plex
- Roku
- SamsungTVPlus
- PlutoTV
- PBS
- PBSKids
- Stirr
- Tubi

### Available Region Parameter Values

Use one of these region codes to specify the region in the `region` parameter:

- `all` (for all regions)
- `ar` (Argentina)
- `br` (Brazil)
- `ca` (Canada)
- `cl` (Chile)
- `de` (Germany)
- `dk` (Denmark)
- `es` (Spain)
- `fr` (France)
- `gb` (United Kingdom)
- `mx` (Mexico)
- `no` (Norway)
- `se` (Sweden)
- `us` (United States)

### Available Sorting Parameter Values (optional)

Use one of the following options in the `sort` parameter to specify how you want to sort the channels:

- `name` (default):  
  Sorts the channels alphabetically by their name.

- `chno`:  
  Sorts the channels by their assigned channel number.

### How to Add the Script to Your Google Account (code.gs)

Go <a href="https://script.google.com/home/start" target="_blank">here</a> and click the "New Project" button in the upper left corner. Then, copy the script from <a href="https://github.com/dtankdempse/free-iptv-channels/blob/main/code.gs" target="_blank">code.gs</a> and paste it into the script editor. Once done, deploy the script.

Follow this video tutorial to learn how to deploy a Google Apps Script:

[How to Deploy a Google Web App](https://www.youtube.com/watch?v=-AlstV1PAaA)

During the deployment process, make sure to select **"Anyone"** for the "Who has access" option, so the app can access the URL and load without requiring authentication.

Once deployed, you will get a URL similar to:

`https://script.google.com/macros/s/...gwlprM_Kn10kT7LGk/exec`

To use the script, you need to add the `region` and `service` parameters at the end of the URL. For example:

`https://script.google.com/macros/s/...gwlprM_Kn10kT7LGk/exec?region=us&service=Plex`

Simply replace `region=us` and `service=Plex` with the appropriate region and service values from the available parameters listed above.

**Tip:** For a cleaner and more concise URL, consider using a URL shortener like [tinyurl.com](https://tinyurl.com/) and appending the necessary parameters at the end.

## Using the Docker Image

Pull the latest version:
`docker pull dtankdemp/free-iptv-channels`

Run the container:
`docker run -p <port>:4242 dtankdemp/free-iptv-channels`

Replace <port> with the desired port (e.g., 8080).

Access the application:
Visit `http://localhost:<port>` in your browser.

## **Running the Script With Node**

The script can also be executed locally as a standalone Node.js server without relying on any external libraries or frameworks. To run it, simply navigate to the project directory and use the following command:

`node node/index.js`

Once the server is running, you can access it locally by navigating to:

`http://localhost:4242`

## Running Chained HTTP Requests (debug utility)

This repository also includes a standalone Python utility:

`request_chain_runner.py`

It executes HTTP requests step-by-step from a JSON config, saves each response
body and metadata (including headers), and lets you reuse values from previous
steps in later requests.

### Quick start

```bash
python3 request_chain_runner.py --config request_chain.example.json --output ./request_chain_output
```

### Placeholder format

You can reference data from earlier steps with:

`{{step_id.path.to.value}}`

Examples:

- `{{site_home.status_code}}`
- `{{site_home.url}}`
- `{{redirect_source.headers.Location}}`

### Notes

- Use this utility only on APIs/sites you are authorized to test.
- Cookies are persisted automatically across steps via a single session.
- Use `allow_redirects: false` in a step if you need to inspect a 301/302 Location header manually.

## Flask Live Web Player (Pydroid 3 / Termux / VLC)

This repository includes a local Flask app:

`flask_live_player.py`

It provides a personalized web page where you can:

- paste a stream URL (m3u8/media),
- optionally set Referer / Origin / User-Agent / extra headers,
- play the stream in browser using HLS.js,
- copy a proxy URL and open it in VLC (Open Network Stream).

### Install dependencies

```bash
python3 -m pip install -r requirements-python.txt
```

### Run

```bash
python3 flask_live_player.py --host 0.0.0.0 --port 8080
```

Open:

`http://127.0.0.1:8080/?name=Player-i-Yt`

### Termux quick steps

```bash
pkg update
pkg install python git
python3 -m pip install --upgrade pip
python3 -m pip install -r requirements-python.txt
python3 flask_live_player.py --host 0.0.0.0 --port 8080
```

### Pydroid 3 quick steps

1. Install Pydroid 3 + pip plugin.
2. In terminal:
   - `pip install -r requirements-python.txt`
   - `python flask_live_player.py --host 0.0.0.0 --port 8080`
3. Open browser at `http://127.0.0.1:8080`.

### Important

Use this player only with streams/endpoints you are authorized to access.

### EPG for TV Guide Information

The EPG URLs are embedded directly within the playlists. If you'd prefer to manually add the EPG guide, you can find the relevant URLs for each service on
this [page](https://github.com/matthuisman/i.mjh.nz/).

## Disclaimer:

This repository has no control over the streams, links, or the legality of the content provided by Pluto, Samsung, Stirr, Tubi, Plex, PBS, and Roku. Additionally, this script simply converts the JSON files provided by i.mjh.nz into an M3U8 playlist. It is the end user's responsibility to ensure the legal use of these streams. We strongly recommend verifying that the content complies with the laws and regulations of your country before use.
