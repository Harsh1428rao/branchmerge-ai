import React from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { Prism as SyntaxHighlighter } from 'react-syntax-highlighter';
import { oneDark } from 'react-syntax-highlighter/dist/esm/styles/prism';
export default function Message({content,onArtifact}) {
  // Turn only canonical citations into internal links; raw HTML remains disabled.
  const text=content.replace(/\[Artifact #(\d+)\]/gi,'[Artifact #$1](#artifact-$1)');
  return <div className="markdown"><ReactMarkdown remarkPlugins={[remarkGfm]} components={{
    a:({href,children})=>href?.match(/^#artifact-\d+$/)?<button className="citation" onClick={()=>onArtifact(Number(href.slice(10)))}>{children}</button>:<a href={href} target="_blank" rel="noreferrer">{children}</a>,
    pre:({children})=><>{children}</>,
    code:({className,children})=>{const lang=/language-(\w+)/.exec(className||'');return lang?<div><button className="link" onClick={()=>navigator.clipboard.writeText(String(children)).catch(()=>alert("Copy failed"))}>Copy code</button><SyntaxHighlighter style={oneDark} language={lang[1]}>{String(children).replace(/\n$/,'')}</SyntaxHighlighter></div>:String(children).includes('\n')?<pre><code>{children}</code></pre>:<code>{children}</code>}
  }}>{text}</ReactMarkdown></div>;
}
