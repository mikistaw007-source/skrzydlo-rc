const fs=require('fs');const t=fs.readFileSync(__dirname+'/node_modules/three/build/three.min.js','utf8');
const s=fs.readFileSync(__dirname+'/src/index.html','utf8');
fs.mkdirSync(__dirname+'/dist',{recursive:true});
fs.writeFileSync(__dirname+'/dist/index.html',s.replace('/*THREE*/',()=>t));
