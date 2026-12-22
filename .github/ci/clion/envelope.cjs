'use strict';
// Node built-ins only. Stdout carries bytes only. No private key in argv or CI.
const fs = require('node:fs');
const c = require('node:crypto');
const magic = Buffer.from('PS5IDE01');
const rsa = {oaepHash:'sha256', padding:c.constants.RSA_PKCS1_OAEP_PADDING};
function main(op,file) {
  const input = fs.readFileSync(0);
  if(op==='new') {
    const {publicKey, privateKey} = c.generateKeyPairSync('rsa', {
      modulusLength:3072,
      publicKeyEncoding:{type:'spki',format:'der'},
      privateKeyEncoding:{type:'pkcs8',format:'der'}
    });
    return Buffer.from(JSON.stringify({recipient:publicKey.toString('base64'), secret:privateKey.toString('base64')}));
  }
  if(op==='seal') {
    const key=c.createPublicKey({key:Buffer.from(input.toString().trim(),'base64'),type:'spki',format:'der'});
    if(key.asymmetricKeyType!=='rsa'||key.asymmetricKeyDetails.modulusLength!==3072)throw Error();
    const sk=c.randomBytes(32), iv=c.randomBytes(12);
    const head=Buffer.concat([magic,iv,c.publicEncrypt({...rsa,key},sk)]);
    const cipher=c.createCipheriv('aes-256-gcm',sk,iv);
    cipher.setAAD(head);
    return Buffer.concat([head,cipher.update(fs.readFileSync(file)),cipher.final(),cipher.getAuthTag()]);
  }
  if(op!=='open')throw Error();
  const data=fs.readFileSync(file);
  if(data.length<420||!magic.equals(data.subarray(0,8)))throw Error();
  const key=c.createPrivateKey({key:Buffer.from(input.toString(),'base64'),type:'pkcs8',format:'der'});
  const sk=c.privateDecrypt({...rsa,key},data.subarray(20,404));
  const cipher=c.createDecipheriv('aes-256-gcm',sk,data.subarray(8,20));
  cipher.setAAD(data.subarray(0,404));
  cipher.setAuthTag(data.subarray(-16));
  return Buffer.concat([cipher.update(data.subarray(404,-16)),cipher.final()]);
}
try { process.stdout.write(main(...process.argv.slice(2))); }
catch { process.stderr.write('CLion envelope unavailable\n'); process.exitCode=1; }
