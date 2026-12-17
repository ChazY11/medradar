const fs = require('fs');
const path = require('path');
const { chromium } = require('playwright');
(async()=>{
  const input=process.argv[2], output=process.argv[3];
  const opt=JSON.parse(fs.readFileSync(input,'utf8'));
  const echarts=path.resolve(__dirname,'../assets/echarts.min.js');
  const svgMode=output.toLowerCase().endsWith('.svg');
  const html=`<!doctype html><html><head><meta charset="utf-8"><style>html,body{margin:0;background:#f7f7f3;font-family:"Noto Sans CJK SC","Microsoft YaHei",sans-serif}#c{width:1600px;height:900px}</style></head><body><div id="c"></div><script>${fs.readFileSync(echarts,'utf8')}</script><script>const chart=echarts.init(document.getElementById('c'),null,{renderer:'${svgMode?'svg':'canvas'}',devicePixelRatio:1});chart.setOption(Object.assign({animation:false},${JSON.stringify(opt)}));</script></body></html>`;
  const browser=await chromium.launch({headless:true,executablePath:'/usr/bin/chromium',args:['--no-sandbox']});
  const page=await browser.newPage({viewport:{width:1600,height:900},deviceScaleFactor:1});
  await page.setContent(html,{waitUntil:'load'});
  await page.evaluate(()=>document.fonts.ready);
  if (svgMode) {
    const markup=await page.locator('#c').innerHTML();
    fs.writeFileSync(output,markup,'utf8');
  } else {
    await page.locator('#c').screenshot({path:output});
  }
  await browser.close();
})().catch(e=>{console.error(e);process.exit(1)});
