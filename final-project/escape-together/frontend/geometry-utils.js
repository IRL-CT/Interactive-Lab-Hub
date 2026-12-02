/* Shared cubic sampling; geometry comes only from map-geometry.json. */
(function(global){
  'use strict';
  function sampleSegment(segment, stepsPerCurve=40){
    const points=[{x:segment.start[0],y:segment.start[1]}];
    let start=segment.start;
    for(const curve of segment.curves){
      for(let step=1;step<=stepsPerCurve;step++){
        const t=step/stepsPerCurve,u=1-t;
        const point=axis=>u*u*u*start[axis]+3*u*u*t*curve.c1[axis]+3*u*t*t*curve.c2[axis]+t*t*t*curve.end[axis];
        points.push({x:point(0),y:point(1)});
      }
      start=curve.end;
    }
    return points;
  }
  function positionAtFraction(config,fraction){
    const segments=config.segments.map(s=>sampleSegment(s));
    const points=segments.flatMap((s,i)=>i?s.slice(1):s);
    const lengths=points.slice(1).map((b,i)=>Math.hypot(b.x-points[i].x,b.y-points[i].y));
    const total=lengths.reduce((a,b)=>a+b,0);let distance=total*Math.max(0,Math.min(1,fraction));
    for(let i=0;i<lengths.length;i++){if(distance<=lengths[i]){const t=distance/lengths[i];return {x:points[i].x+(points[i+1].x-points[i].x)*t,y:points[i].y+(points[i+1].y-points[i].y)*t};}distance-=lengths[i];}
    return {...config.exit};
  }
  global.MapGeometryUtils={sampleSegment,positionAtFraction};
})(window);
