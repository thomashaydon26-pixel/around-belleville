"""Makes every icon and splash image from the logo. python assets/make.py"""
from pathlib import Path
W='M12 11A3 3 0 0 1 15 8H53A20 20 0 0 1 63.86 44.79A22 22 0 0 1 79.17 60C54 75 36 48 12 61ZM30 42H54V28L42 18L30 28Z';B='M12 72C36 59 54 86 79.42 71A22 22 0 0 1 58 88H15A3 3 0 0 1 12 85Z'
A=Path(__file__).resolve().parent.parent;R=A/'android/app/src/main/res'
def vec(name,vp,sc,dp,blue='#a9d3e2'):
    tx=round((vp-96*sc)/2+2.3*sc,2);ty=round((vp-96*sc)/2,2)
    (R/'drawable'/f'{name}.xml').write_text(f'<vector xmlns:android="http://schemas.android.com/apk/res/android" android:width="{dp}dp" android:height="{dp}dp" android:viewportWidth="{vp}" android:viewportHeight="{vp}">\n  <group android:scaleX="{sc}" android:scaleY="{sc}" android:translateX="{tx}" android:translateY="{ty}">\n    <path android:fillColor="#ffffff" android:fillType="evenOdd" android:pathData="{W}"/>\n    <path android:fillColor="{blue}" android:pathData="{B}"/>\n  </group>\n</vector>\n')
for f in [p for p in R.rglob('*') if p.is_file() and (p.name.startswith('ic_launcher') or p.name=='splash.png')]: f.unlink()
(R/'drawable').mkdir(exist_ok=True);(R/'mipmap-anydpi-v26').mkdir(exist_ok=True)
vec('ic_launcher_foreground',108,.6,108);vec('ic_launcher_mono',108,.6,108,'#ffffff');vec('ic_stat_yb',96,1,24,'#ffffff');vec('splash_logo',108,.55,288)
for n in('ic_launcher','ic_launcher_round'):(R/'mipmap-anydpi-v26'/f'{n}.xml').write_text('<?xml version="1.0" encoding="utf-8"?>\n<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n  <background android:drawable="@color/yb"/>\n  <foreground android:drawable="@drawable/ic_launcher_foreground"/>\n  <monochrome android:drawable="@drawable/ic_launcher_mono"/>\n</adaptive-icon>\n')
(R/'values/colors.xml').write_text('<?xml version="1.0" encoding="utf-8"?>\n<resources>\n  <color name="yb">#0D5470</color>\n  <color name="colorPrimary">#0D5470</color>\n  <color name="colorPrimaryDark">#0D5470</color>\n  <color name="colorAccent">#0D5470</color>\n</resources>\n')
(R/'values/styles.xml').write_text('''<?xml version="1.0" encoding="utf-8"?>
<resources>
  <style name="AppTheme" parent="Theme.AppCompat.DayNight.NoActionBar">
    <item name="colorPrimary">@color/yb</item><item name="colorPrimaryDark">@color/yb</item><item name="colorAccent">@color/yb</item><item name="android:windowBackground">@color/yb</item>
  </style>
  <style name="AppTheme.NoActionBar" parent="AppTheme"/>
  <style name="AppTheme.NoActionBarLaunch" parent="Theme.SplashScreen">
    <item name="windowSplashScreenBackground">@color/yb</item><item name="windowSplashScreenAnimatedIcon">@drawable/splash_logo</item><item name="postSplashScreenTheme">@style/AppTheme.NoActionBar</item>
  </style>
</resources>
''')
# pictures for the iPhone app and both store pages
from playwright.sync_api import sync_playwright
svg=lambda s:f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 96 96" style="width:{s}px;height:{s}px"><path fill="#fff" fill-rule="evenodd" d="{W}"/><path fill="#a9d3e2" d="{B}"/></svg>'
def shot(b,w,h,body,out): g=b.new_page(viewport=dict(width=w,height=h));g.set_content(f'<body style="margin:0;width:{w}px;height:{h}px;background:#0d5470;display:grid;place-items:center;font-family:Inter,system-ui,sans-serif;color:#fff">{body}</body>');Path(out).parent.mkdir(parents=True,exist_ok=True);g.screenshot(path=str(out),omit_background=False);g.close()
with sync_playwright() as p:
    b=p.chromium.launch();I=A/'ios/App/App/Assets.xcassets'
    for f in (I/'AppIcon.appiconset').glob('*.png'): shot(b,1024,1024,svg(720),f)
    for f in (I/'Splash.imageset').glob('*.png'): shot(b,2732,2732,svg(520),f)
    shot(b,512,512,svg(360),A/'store/play-icon-512.png')
    shot(b,1024,500,f'<div style="display:flex;align-items:center;gap:44px">{svg(230)}<div><div style="font-size:76px;font-weight:700;letter-spacing:-2px;line-height:1.05">Your<br>Belleville</div><div style="font-size:30px;margin-top:18px;color:#cfe6ef">Your street, buses, events and council</div></div></div>',A/'store/play-feature-1024x500.png')
from PIL import Image
for f in list((A/'ios/App/App/Assets.xcassets/AppIcon.appiconset').glob('*.png')): Image.open(f).convert('RGB').save(f)      # Apple refuses icons with transparency
