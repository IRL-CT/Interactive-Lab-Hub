/* State transport is intentionally separate from the view. No network is connected. */
(function (global) {
  'use strict';
  function createStateAdapter(onChange) {
    let latest = null, identity = null;
    return {
      receive(snapshot) {
        if (!snapshot || !Number.isSafeInteger(snapshot.stateVersion) || snapshot.stateVersion < 0 ||
            !['A','B'].includes(snapshot.currentPlayer) || ![1,2,3,'COMPLETE'].includes(snapshot.level) ||
            typeof snapshot.phase !== 'string' || typeof snapshot.partnerConnected !== 'boolean' ||
            typeof snapshot.paused !== 'boolean' || !snapshot.publicState || typeof snapshot.publicState !== 'object' ||
            !snapshot.privateState || typeof snapshot.privateState !== 'object' ||
            (latest && snapshot.stateVersion <= latest.stateVersion) ||
            (identity && snapshot.currentPlayer !== identity)) return false;
        const clone = JSON.parse(JSON.stringify(snapshot));
        identity = clone.currentPlayer;
        latest = clone;
        onChange(JSON.parse(JSON.stringify(clone)));
        return true;
      },
      getLatest() { return latest ? JSON.parse(JSON.stringify(latest)) : null; }
    };
  }
  global.createStateAdapter = createStateAdapter;
})(window);
