function sendUrlToServer(url) {
  if (url && url.startsWith("https://bgp.tools")) {
    fetch("http://127.0.0.1:5000/update_url", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ url: url }),
    })
    .catch(error => console.error("Could not connect to Rich Presence server:", error));
  }
}

chrome.tabs.onUpdated.addListener((tabId, changeInfo, tab) => {
  if (changeInfo.status === 'complete' && tab.active) {
    sendUrlToServer(tab.url);
  }
});

chrome.tabs.onActivated.addListener(activeInfo => {
  chrome.tabs.get(activeInfo.tabId, (tab) => {
    sendUrlToServer(tab.url);
  });
});
