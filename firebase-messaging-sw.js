importScripts('https://www.gstatic.com/firebasejs/10.13.0/firebase-app-compat.js');
importScripts('https://www.gstatic.com/firebasejs/10.13.0/firebase-messaging-compat.js');

firebase.initializeApp({
  apiKey: "AIzaSyBGnUen9rdT7h1nxGsPzuvjJadB3EU_Hok",
  messagingSenderId: "914939673355",
  appId: "1:914939673355:web:20821bd1a6361d1205800e",
  projectId: "fa-project-fd9a0",
});

const messaging = firebase.messaging();

messaging.onBackgroundMessage((payload) => {
  self.registration.showNotification(
    payload.notification?.title ?? '2FA код',
    { body: payload.notification?.body ?? '' }
  );
});
