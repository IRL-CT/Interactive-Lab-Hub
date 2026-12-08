/* Role-only landing: no game command is sent until the player chooses an action. */
(function(){
'use strict';
const params=new URLSearchParams(location.search),player=params.get('player'),token=params.get('token'),port=params.get('port')||'8766';
const $=id=>document.getElementById(id);
if(!['A','B'].includes(player)||!token||!/^\d{1,5}$/.test(port)||Number(port)>65535){
 $('entry-error').hidden=false;$('start-new-game').hidden=true;$('choose-challenge').disabled=true;return;
}
$('player-label').textContent='PLAYER '+player;
function link(challenge,newGame=false){
 const query=new URLSearchParams({token,port,choose:'1'});
 if(challenge===1)query.set('camera','1');
 if(challenge===3)query.set('chapter','3');
 if(newGame)query.set('new','1');
 return '/?'+query;
}
$('start-new-game').href=link(1,true);
for(const item of document.querySelectorAll('[data-game]'))item.href=link(Number(item.dataset.game));
$('choose-challenge').onclick=()=>{
 const options=$('challenge-options');options.hidden=!options.hidden;
 $('choose-challenge').setAttribute('aria-expanded',String(!options.hidden));
};
})();
