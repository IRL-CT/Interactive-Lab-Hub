// Generates both the inline artwork and browser geometry data from one JSON source.
const fs=require('fs'),path=require('path');const root=path.resolve(__dirname,'..');
const config=JSON.parse(fs.readFileSync(path.join(root,'map-geometry.json'),'utf8'));
const d=segment=>'M '+segment.start.join(' ')+' '+segment.curves.map(c=>`C ${c.c1.join(' ')} ${c.c2.join(' ')} ${c.end.join(' ')}`).join(' ');
const roads=config.segments.map(s=>`<path id="road-${s.id}" d="${d(s)}" fill="none" stroke="#a6cbb2" stroke-width="${config.pathWidth}" stroke-linejoin="round" stroke-linecap="round"/>`).join('\n');
// Opaque road-colored backing conceals the road; translucent, irregular
// paper clouds above it soften the transition and let nearby scenery show.
// Individual paper clouds are whole shapes: only the road backing is clipped.
// Clouds may overlap neighboring segments and disappear with their own segment.
const cloudShape='M 8 45 C 3 32 14 22 27 24 C 34 9 54 8 64 21 C 76 12 92 18 94 31 C 108 28 119 38 117 50 C 128 61 119 74 106 73 C 97 84 80 85 69 78 C 54 86 39 81 35 71 C 21 72 11 64 12 54 C 7 52 6 48 8 45 Z';
const layouts=[
  [[24,282,1.25,'#d4e1cf'],[91,207,1.19,'#f2d9cf'],[166,119,1.24,'#d7e3d4']],
  [[233,112,1.22,'#ece0ce'],[305,219,1.25,'#d5e3d2'],[394,210,1.22,'#f1d8cc'],[464,105,1.22,'#d7e3d4']],
  [[513,112,1.2,'#e4dfd1'],[577,190,1.23,'#d4e3d2'],[642,263,1.2,'#f1d9cf']]
];
const fog=config.segments.map((s,i)=>{
  const clouds=layouts[i].map(([x,y,scale,color])=>`<path class="paper-cloud" d="${cloudShape}" transform="translate(${x} ${y}) scale(${scale})" fill="${color}" opacity=".8"/>`).join('');
  return `<g id="fog-${s.id}" class="fog-layer" aria-hidden="true"><path class="fog-road-backing" d="${d(s)}" fill="none" stroke="#f9edd5" stroke-width="${config.pathWidth+4}" stroke-linejoin="round" stroke-linecap="round" clip-path="url(#fog-clip-${s.id})"/>${clouds}</g>`;
}).join('\n');
const cp=config.checkpoints.map(c=>`<g id="checkpoint-zone-${c.id}"><circle cx="${c.x}" cy="${c.y}" r="24" fill="#a6cbb2"/><circle id="nav-checkpoint-${c.id}" class="nav-checkpoint" cx="${c.x}" cy="${c.y}" r="13"/></g>`).join('\n');
const svg=`<svg class="navigation-map" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${config.dimensions.width} ${config.dimensions.height}" role="img" aria-label="A winding paper path with two checkpoints and an exit">
<!-- Editable decorative paper landscape; independent of route geometry. -->
<defs>
<mask id="landscape-clearance"><rect width="800" height="450" fill="white"/>${config.segments.map(s=>`<path d="${d(s)}" fill="none" stroke="black" stroke-width="${config.pathWidth+20}" stroke-linecap="round" stroke-linejoin="round"/>`).join('')}</mask>
</defs>
<rect width="800" height="450" fill="#f9edd5"/>
<g id="decorative-landscape" aria-hidden="true" mask="url(#landscape-clearance)">
<!-- Broad irregular paper fields frame the maze. -->
<path d="M0 0 H800 V55 L760 67 717 58 665 78 617 60 566 76 522 58 475 73 423 55 378 76 331 61 285 79 233 59 187 75 137 57 91 77 45 59 0 74Z" fill="#d5e4cb"/>
<path d="M0 384 L45 370 99 383 155 370 213 390 264 375 315 394 365 381 416 401 465 385 519 401 576 383 624 401 687 381 738 397 800 379 V450 H0Z" fill="#dce9cc"/>
<path d="M0 406 L41 397 93 406 133 395 184 414 239 402 285 418 328 409 380 424 428 409 475 426 530 411 582 425 630 410 687 425 745 409 800 421 V450 H0Z" fill="#b8d5b6"/>
<!-- A few colored patches echo cut-paper fields without competing with the road. -->
<path d="M5 82 L58 72 110 84 126 109 87 117 42 108 4 117Z" fill="#f4cb78"/>
<path d="M609 77 L660 64 712 75 757 68 799 82 799 111 749 101 706 111 658 100 615 110Z" fill="#efb2a4"/>
<path d="M300 391 L336 382 370 391 397 387 425 401 413 411 369 405 333 412 299 404Z" fill="#f3c17d"/>
<!-- Two large flat-cut trees. -->
<g id="tree-left"><path d="M65 168 L79 168 80 221 64 221Z" fill="#d57d62"/><path d="M71 80 L45 119 54 118 30 151 42 150 21 182 123 182 103 150 112 151 90 118 99 119Z" fill="#519b82"/></g>
<g id="tree-right"><path d="M715 163 L729 164 730 218 714 218Z" fill="#d57d62"/><path d="M721 75 L693 115 703 114 679 148 690 146 670 180 773 180 753 147 765 148 742 114 752 116Z" fill="#72b89c"/></g>
<!-- Paper house tucked into the inside of the first bend. -->
<g id="paper-house"><path d="M222 274 L265 274 267 325 224 326Z" fill="#ee6b65"/><path d="M214 276 L243 246 276 275 267 282 222 283Z" fill="#326fba"/><path d="M229 288 h14 v14 h-14Z" fill="#f5bd4d"/><path d="M236 288 v14 M229 295 h14" stroke="#ee6b65" stroke-width="2"/><path d="M250 302 h10 v23 h-10Z" fill="#f9edd5"/><circle cx="257" cy="314" r="1.6" fill="#203e38"/></g>
<!-- Pond, simple bench and two flowers. -->
<g id="pond-and-flowers"><path d="M528 338 L535 327 550 321 574 322 590 332 592 342 580 352 555 355 537 350Z" fill="#90b3d1"/><path d="M543 334 L578 334 581 342 546 342Z" fill="#d57d62"/><path d="M549 342 h4 v8 h-4Z M572 342 h4 v8 h-4Z" fill="#a96054"/><path d="M190 334 v-22 M207 339 v-17" stroke="#519b82" stroke-width="4"/><path d="M190 331 l-10 -7 2 8 8 5 9 -8 -2 -6Z M207 337 l-8 -7 1 7 7 5 8 -8 -2 -5Z" fill="#72b89c"/><path d="M181 311 l4 -7 7 -2 6 4 1 6 -5 6 -8 1 -5 -4Z M201 322 l3 -5 6 -1 5 4 -1 6 -5 3 -6 -2Z" fill="#f5bd4d"/><circle cx="190" cy="310" r="3" fill="#d57d62"/><circle cx="208" cy="323" r="2.5" fill="#d57d62"/></g>
<!-- Floating clouds and little paper details. -->
<g id="paper-accents"><path d="M283 68 l3 -10 10 -5 7 2 8 -7 11 1 7 6 9 1 6 8 -1 8 -8 5 h-40Z M468 79 l3 -9 9 -4 7 1 7 -6 10 1 7 6 8 1 5 8 -2 8 -8 4 h-34Z" fill="#f8d38a"/><path d="M146 59 l8 -7 9 5 -1 10 -10 3Z M632 402 l8 -6 9 6 -3 9 -10 2Z" fill="#ee6b65"/><path d="M368 80 l7 -6 8 4 -2 9 -9 2Z M764 369 l8 -6 9 6 -2 9 -10 2Z" fill="#f5bd4d"/><path d="M316 358 l-4 -17 9 8 5 -12 5 12 9 -7 -3 16Z M642 366 l-3 -16 8 7 5 -10 5 11 9 -8 -3 16Z" fill="#72b89c"/></g>
</g>
<!-- Three roads and fog paths are generated from map-geometry.json. -->
<g id="road-layer">${roads}</g>
<defs>${config.segments.map((s,i)=>{const left=i===0?0:config.checkpoints[i-1].x;const right=i===config.segments.length-1?config.dimensions.width:config.checkpoints[i].x;return `<clipPath id="fog-clip-${i}"><rect x="${left}" y="0" width="${right-left}" height="${config.dimensions.height}"/></clipPath>`}).join('')}</defs>
<g id="fog-layer">${fog}</g>
<g id="safe-areas" aria-hidden="true"><circle cx="${config.start.x}" cy="${config.start.y}" r="24" fill="#a6cbb2"/>${cp}<circle id="exit-safe" cx="${config.exit.x}" cy="${config.exit.y}" r="24" fill="#a6cbb2"/></g>
<g id="map-markers"><text x="${config.start.x}" y="${config.start.y+43}" text-anchor="middle" fill="#203e38" font-size="12" font-weight="bold">START</text><text id="checkpoint-label-1" x="${config.checkpoints[0].x}" y="${config.checkpoints[0].y-30}" text-anchor="middle" fill="#203e38" font-size="12" font-weight="bold">CP 1</text><text id="checkpoint-label-2" x="${config.checkpoints[1].x}" y="${config.checkpoints[1].y-30}" text-anchor="middle" fill="#203e38" font-size="12" font-weight="bold">CP 2</text><g id="exit-marker"><circle class="nav-exit" cx="${config.exit.x}" cy="${config.exit.y}" r="19" fill="#f5bd4d"/><text x="${config.exit.x}" y="${config.exit.y+5}" text-anchor="middle" fill="#203e38" font-size="15" font-weight="bold">★</text><text x="${config.exit.x}" y="${config.exit.y+43}" text-anchor="middle" fill="#203e38" font-size="12" font-weight="bold">EXIT</text></g><circle id="nav-player" class="nav-player" cx="${config.start.x}" cy="${config.start.y}" r="${config.playerRadius}" fill="#ee6b65"/></g>
</svg>`;
const index=path.join(root,'frontend/index.html'),html=fs.readFileSync(index,'utf8');
fs.writeFileSync(index,html.replace(/<svg class="navigation-map"[\s\S]*?<\/svg>/,svg));
fs.writeFileSync(path.join(root,'frontend/map.svg'),svg);
fs.writeFileSync(path.join(root,'frontend/map-data.js'),'// Generated from ../map-geometry.json by tools/build-map.cjs.\nwindow.MapGeometry = '+JSON.stringify(config,null,2)+';\n');
