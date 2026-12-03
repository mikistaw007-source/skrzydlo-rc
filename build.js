const fs=require('fs');const t=fs.readFileSync(__dirname+'/node_modules/three/build/three.min.js','utf8');
const s=fs.readFileSync(__dirname+'/src/index.html','utf8');
fs.mkdirSync(__dirname+'/dist',{recursive:true});
const L=['GLTFLoader','OBJLoader'].map(n=>fs.readFileSync(__dirname+'/node_modules/three/examples/js/loaders/'+n+'.js','utf8')).join('\n');
fs.writeFileSync(__dirname+'/dist/index.html',s.replace('/*THREE*/',()=>t).replace('/*LOADERS*/',()=>L));
