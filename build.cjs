const fs = require('node:fs');
fs.mkdirSync('dist',{recursive:true});
fs.copyFileSync('web/style.css','dist/style.css');
fs.writeFileSync('dist/index.html',fs.readFileSync('web/index.html','utf8')
  .replace('Check an endpoint or track its health over time.', 'Check a public HTTPS API. Keep this tab open for repeat checks.')
  .replace('Local workspace','Saved in this browser')
  .replace('URLs are stored locally. Leave out API keys and secrets.', 'Checks send URLs to Vercel. Never enter API keys or secrets.')
  .replace('Try an example','Public URLs only · No secrets · Try'));
fs.writeFileSync('dist/app.js',fs.readFileSync('web/app.js','utf8').replaceAll('\r\n','\n')
  .replace('async function api(', 'async function localApi(')
  .replace('Local server online','Browser monitoring')
  .replace('Server offline','Storage unavailable')
  .replace('refresh();\nsetInterval(refresh,3000);','') + '\n'+fs.readFileSync('web/cloud.js','utf8') + '\nrefresh();');

