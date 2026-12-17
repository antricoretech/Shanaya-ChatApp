export function ThemeBootstrap() {
  const script = `(function(){try{var m=document.cookie.match(/(?:^|;\\s*)shanaya_theme=(atelier|rose-midnight)/);var t=(m&&m[1])||localStorage.getItem('shanaya:theme')||'atelier';if(t!=='atelier'&&t!=='rose-midnight')t='atelier';var d=document.documentElement;d.dataset.theme=t;d.style.colorScheme=t==='rose-midnight'?'dark':'light';var meta=document.querySelector('meta[name="theme-color"]');if(meta)meta.setAttribute('content',t==='rose-midnight'?'#17141D':'#FAF7F4');}catch(e){}})();`;
  return <script dangerouslySetInnerHTML={{ __html: script }} />;
}
