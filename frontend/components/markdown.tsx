import ReactMarkdown, { type Options } from "react-markdown";
import remarkGfm from "remark-gfm";

const remark: Options["remarkPlugins"] = [[remarkGfm, { singleTilde: false }]];
const NO_PICTURES = ["img"]; // an address in someone's document could be used to track the reader

/** Text written by the AI. HTML inside it is shown as plain text and never runs. */
export default function Markdown({ text, rehype }: { text: string; rehype?: Options["rehypePlugins"] }) {
  return (
    <ReactMarkdown remarkPlugins={remark} rehypePlugins={rehype} disallowedElements={NO_PICTURES}>
      {text}
    </ReactMarkdown>
  );
}
