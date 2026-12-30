// Runs in the background of the browser, also when the site is closed.

self.addEventListener("push", (event) => {
  let message = {};
  try {
    message = event.data.json().data ?? {};
  } catch {
    // Browsers insist that every message shows something
  }
  event.waitUntil(
    self.registration.showNotification(message.title || "Study Assistant", {
      body: message.body || "You have a new notification.",
      icon: "/icon-192.png",
      tag: message.id, // the same message twice shows once
      data: message.link,
    }),
  );
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const home = self.location.origin;
  let page = new URL(event.notification.data || "/notifications", home);
  if (page.origin !== home) page = new URL("/notifications", home);
  event.waitUntil(
    (async () => {
      const windows = await self.clients.matchAll({ type: "window" });
      if (windows[0]) {
        try {
          await windows[0].navigate(page.href);
          return await windows[0].focus();
        } catch {
          // Some browsers do not allow it. A new window always works
        }
      }
      return self.clients.openWindow(page.href);
    })(),
  );
});

// Without waiting for old pages to close, so that a correction works at once
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (event) => event.waitUntil(self.clients.claim()));
