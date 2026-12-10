import { Fragment } from "react";

export interface RichTextProps {
  text: string;
}

/**
 * Render clean UTF-8 prose with optional minimal Markdown `*italics*`
 * without using dangerouslySetInnerHTML.
 */
export function RichText({ text }: RichTextProps) {
  const parts = text.split(/(\*[^*\n]+\*)/g);
  return (
    <>
      {parts.map((part, idx) => {
        if (part.length > 2 && part.startsWith("*") && part.endsWith("*")) {
          return <em key={idx}>{part.slice(1, -1)}</em>;
        }
        return <Fragment key={idx}>{part}</Fragment>;
      })}
    </>
  );
}
