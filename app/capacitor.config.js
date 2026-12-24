// APP_URL is only for testing: it points the app at a test copy instead of the live site.
const test = process.env.APP_URL;
module.exports = {
  appId: 'ca.yourbelleville.app', appName: 'Your Belleville', webDir: 'www', backgroundColor: '#0d5470', appendUserAgent: 'YourBellevilleApp/1.0',
  server: { url: test || 'https://yourbelleville.ca/', errorPath: 'offline.html', allowNavigation: ['yourbelleville.ca', 'www.yourbelleville.ca'], ...(test ? { cleartext: true } : {}) },
  ios: { contentInset: 'never' },
  plugins: { SystemBars: { style: 'DARK' }, LocalNotifications: { smallIcon: 'ic_stat_yb', iconColor: '#0d5470' }, SplashScreen: { launchAutoHide: true } },
};
