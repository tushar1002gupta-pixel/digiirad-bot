# Digi Irada: daily Instagram bot

Every day at **7:30 PM IST** it picks the best digital marketing news (Google Ads, Meta, SEO, Bing),
writes the content with Gemini, makes the visuals and posts them.
**Every day = 6-slide carousel, posted automatically. Reels are made when you run the workflow by hand, then wait for your OK in Telegram.**

Runs free on GitHub Actions. Your computer does not need to be on.

## One-time setup (about 45 minutes)

### 1. GitHub
1. Create a **public** repository (Instagram must fetch images/videos from a public URL).
2. Upload everything in this folder, including the `.github` folder.
3. Settings > Actions > General > Workflow permissions > **Read and write permissions**.

### 2. Gemini key (free)
Get a key at https://aistudio.google.com/apikey. You will save it as `GEMINI_API_KEY`.

### 3. Instagram access
1. Instagram app > Settings > switch to a **Professional account** (Creator or Business).
2. Create a Facebook Page and link it to the Instagram account (Instagram > Edit profile > Page).
3. Go to https://developers.facebook.com > My Apps > Create App (type: Business). Note the **App ID** and **App Secret** (App settings > Basic).
4. Open the Graph API Explorer (Tools menu). Select your app, then add permissions:
   `instagram_basic`, `instagram_content_publish`, `pages_show_list`, `pages_read_engagement`, `business_management`.
   Click **Generate Access Token** and log in (choose your Page and Instagram account).
5. Make it long-lived (paste in a browser):
   `https://graph.facebook.com/v23.0/oauth/access_token?grant_type=fb_exchange_token&client_id=APP_ID&client_secret=APP_SECRET&fb_exchange_token=SHORT_TOKEN`
6. Get the Page token (this one does **not expire**):
   `https://graph.facebook.com/v23.0/me/accounts?access_token=LONG_TOKEN`
   Copy the `access_token` and `id` of your Page. That access_token is your `IG_ACCESS_TOKEN`.
7. Get your Instagram user ID:
   `https://graph.facebook.com/v23.0/PAGE_ID?fields=instagram_business_account&access_token=PAGE_TOKEN`
   The `instagram_business_account.id` is your `IG_USER_ID`.

Posting to your own account works with the app in Development mode. No app review is needed.

### 4. Add secrets and settings in GitHub
Settings > Secrets and variables > Actions:
- **Secrets:** `GEMINI_API_KEY`, `IG_USER_ID`, `IG_ACCESS_TOKEN`
- **Variables:** `IG_HANDLE` (your real handle, for example `@digiirada`), `BRAND_NAME` (optional, default "Digi Irada")
- Optional Telegram alerts: secrets `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`

### 5. Test
Actions > "Digi Irada daily post" > Run workflow.
- First run with `dry_run = true`. It generates the media and commits it to the `media/` folder so you can look at it.
- Then run again with `dry_run = false` and `post_type = carousel` (and once with `reel`).
After that it runs by itself every day.

## Local preview (no Instagram needed)
```
pip install -r requirements.txt
export GEMINI_API_KEY=your_key
python main.py generate --type carousel     # or reel
```
Look inside `media/`. You need ffmpeg installed for reels.

## Customising
- **Time:** edit the cron line in `.github/workflows/daily.yml` (it is in UTC; IST = UTC + 5:30).
- **News sources:** edit `FEEDS` in `config.py`. Broken feeds are skipped and logged.
- **Reel music:** put a royalty-free track at `assets/music.mp3`. Use only music you have the rights to.
- **Colors and fonts:** top of `design.py`. Put `Bold.ttf` and `Regular.ttf` in `assets/fonts/` to use your own font.
- **Gemini model:** set variable/secret `GEMINI_MODEL` if the default name is retired.
- **Graph API version:** set `GRAPH_VERSION` if `v23.0` is retired.

## Good to know
- The AI is told to use only facts from the article, but still skim the first few posts, since Instagram has no undo for a wrong fact.
- Scheduled GitHub runs can start 5 to 30 minutes late.
- GitHub pauses scheduled workflows in repos with no activity for 60 days. The bot's daily commits should prevent this, but check the Actions tab now and then.
- The `media/` folder is replaced daily, but Git history keeps old files and grows a few MB per day.
