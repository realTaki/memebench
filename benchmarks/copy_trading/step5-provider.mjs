export function step5Base(){
  const url=new URL(process.env.STEP5_BASE_URL);
  if(url.protocol!=='https:'||url.username||url.password||url.search||url.hash)
    throw Error('STEP5_BASE_URL must be a plain HTTPS base URL');
  if(!process.env.STEP5_API_KEY||process.env.STEP5_MODEL!=='step-5')
    throw Error('Set STEP5_API_KEY and STEP5_MODEL=step-5');
  return url.href.replace(/\/+$/,'');
}
