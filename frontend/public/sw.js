/* Minimal service worker for web push — extend with push event handlers + analytics. */
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));
self.addEventListener("push", (event) => {
  let data = {};
  try {
    data = event.data ? event.data.json() : {};
  } catch {
    data = { title: "Update", body: event.data ? event.data.text() : "" };
  }
  const title = data.title || "Notification";
  const options = {
    body: data.body || "",
    icon: data.icon,
    data: data.data || {},
  };
  event.waitUntil(self.registration.showNotification(title, options));
});
self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const url = event.notification.data?.url || event.notification.data?.data?.url;
  if (url) {
    event.waitUntil(self.clients.openWindow(url));
  }
});
