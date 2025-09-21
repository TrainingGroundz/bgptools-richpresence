# BGP.tools Rich Presence for Discord

This is a fun, personal project created to practice programming by connecting two things I enjoy: Discord and networking tools like [bgp.tools](https://bgp.tools).

It connects your browser to Discord, allowing your status to dynamically update with information from the BGP.tools page you are currently viewing.

![Screenshot Rich Presence](assets/screenshot.png)

---

## Built With

*   **BeautifulSoup4, Flask, JavaScript, Pypresence, Python and Requests**

---

## How to Use

### 1. Create Your Discord Application (Crucial Step xD)

You need an Application ID so Discord knows what to display.

1.  Go to the [**Discord Developer Portal**](https://discord.com/developers/applications) and click **New Application**.
2.  Give it a name. (This is the name that will appear in your status)
3.  On the **OAuth2** page, find and copy your **CLIENT ID**.

### 2. Download Files

You don't need Git! Just grab the files from the latest release.

1.  Go to the [**Releases page**](https://github.com/TrainingGroundz/bgptools-richpresence/releases/latest).
2.  Under **Assets**, download these two files:
    *   `extension.zip`
    *   `Source code (zip)`

### 3. Configure and Run the Server

1.  **Unzip** the `Source code (zip)` file into a folder somewhere you'll remember.
2.  Inside that folder, open the `richpresence_server.py` file in a text editor.
3.  Find this line near the top and **paste your Client ID** from Step 1:
    ```python
    CLIENT_ID = 'YOUR_CLIENT_ID_HERE'
    ```
4.  Open your terminal (Command Prompt, PowerShell, etc.) **inside that same folder**.
5.  Install all the necessary libraries by running:
    ```bash
    pip install -r requirements.txt
    ```
6.  With your Discord app open, run the server:
    ```bash
    python richpresence_server.py
    ```
    If you see `Connected to Discord! All good.`, you're all set here! Leave this terminal window running.

### 4. Install the Browser Extension

1.  **Unzip** the `extension.zip` file you downloaded. This will create an `extension` folder.
2.  In your browser (Chrome/Edge), go to the extensions page: `chrome://extensions`.
3.  Enable **Developer Mode** using the toggle switch.
4.  Click **"Load unpacked"** and select the **`extension` folder you just unzipped**.

That's it! Now just browse the [bgp.tools](https://bgp.tools) website, and your custom Discord status will appear automatically.