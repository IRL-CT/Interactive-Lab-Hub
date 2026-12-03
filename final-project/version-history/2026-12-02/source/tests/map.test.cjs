const fs=require('fs'),path=require('path'),vm=require('vm'),assert=require('assert');
const root=path.resolve(__dirname,'..'),config=JSON.parse(fs.readFileSync(path.join(root,'map-geometry.json'),'utf8'));
const html=fs.readFileSync(path.join(root,'frontend/index.html'),'utf8'),svg=fs.readFileSync(path.join(root,'frontend/map.svg'),'utf8');
const ctx={window:{}};vm.createContext(ctx);vm.runInContext(fs.readFileSync(path.join(root,'frontend/map-data.js'),'utf8'),ctx);vm.runInContext(fs.readFileSync(path.join(root,'frontend/geometry-utils.js'),'utf8'),ctx);assert.deepEqual(JSON.parse(JSON.stringify(ctx.window.MapGeometry)),config);
const utils=ctx.window.MapGeometryUtils;const d=s=>'M '+s.start.join(' ')+' '+s.curves.map(c=>`C ${c.c1.join(' ')} ${c.c2.join(' ')} ${c.end.join(' ')}`).join(' ');
assert.equal(config.dimensions.width,800);assert.equal(config.dimensions.height,450);assert.equal(config.segments.length,3);assert.deepEqual(config.segments[0].start,[config.start.x,config.start.y]);
let route=[],arc=0;
config.segments.forEach((s,i)=>{
 assert.equal(s.id,i);const end=s.curves.at(-1).end, target=i<2?config.checkpoints[i]:config.exit;assert.deepEqual(end,[target.x,target.y]);if(i<2)assert.deepEqual(config.segments[i+1].start,end);
 assert(html.includes(`id="road-${i}" d="${d(s)}"`));assert(html.includes(`id="fog-${i}" class="fog-layer"`));assert(html.includes(`clip-path="url(#fog-clip-${i})"`));assert(svg.includes(`id="road-${i}" d="${d(s)}"`));
 const pts=utils.sampleSegment(s,100);for(let k=1;k<pts.length;k++)assert(pts[k].x>=pts[k-1].x-1e-8,'fog clips require monotonic x');assert.deepEqual([pts[0].x,pts[0].y],s.start);assert.deepEqual([pts.at(-1).x,pts.at(-1).y],end);
 for(let j=0;j<pts.length;j++){if(route.length&&j===0)continue;let p=pts[j];if(route.length)arc+=Math.hypot(p.x-route.at(-1).x,p.y-route.at(-1).y);route.push({...p,arc});assert(p.x>=config.pathWidth/2&&p.x<=800-config.pathWidth/2&&p.y>=config.pathWidth/2&&p.y<=450-config.pathWidth/2)}
});
for(let i=0;i<route.length;i++)for(let j=i+1;j<route.length;j++)if(route[j].arc-route[i].arc>180)assert(Math.hypot(route[j].x-route[i].x,route[j].y-route[i].y)>config.pathWidth,'nonlocal path overlap');
let start=utils.positionAtFraction(config,0),end=utils.positionAtFraction(config,1);assert(Math.hypot(start.x-config.start.x,start.y-config.start.y)<1e-6);assert(Math.hypot(end.x-config.exit.x,end.y-config.exit.y)<1e-6);
console.log('Passed map: three connected sampled segments, checkpoint boundaries, bounds, nonlocal separation, start/exit, geometry/fog alignment and generated-data equality.');
