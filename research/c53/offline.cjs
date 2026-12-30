const net=require('node:net');
const connect=net.Socket.prototype.connect;
net.Socket.prototype.connect=function(...args){
 const arg=Array.isArray(args[0])?args[0][0]:args[0];
 if(arg?.host && !['localhost','127.0.0.1','::1'].includes(arg.host))throw Error('Offline C53 check');
 return connect.apply(this,args)
};
require('node:sqlite').DatabaseSync=class{constructor(){throw Error('SQL excluded by C53')}};
require('node:module').syncBuiltinESMExports();
