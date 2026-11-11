import { forwardRef, useEffect, useImperativeHandle, useRef } from "react";
import { history, historyKeymap, indentWithTab } from "@codemirror/commands";
import {
  bracketMatching,
  defaultHighlightStyle,
  HighlightStyle,
  indentUnit,
  syntaxHighlighting,
} from "@codemirror/language";
import { EditorState, Transaction } from "@codemirror/state";
import {
  drawSelection,
  highlightActiveLine,
  highlightActiveLineGutter,
  keymap,
  lineNumbers,
} from "@codemirror/view";
import { EditorView } from "@codemirror/view";
import { tags } from "@lezer/highlight";
import { miniLangLanguage } from "./minilangLanguage";

export type SourcePosition = {
  start_line: number;
  start_column: number;
  end_line?: number;
  end_column?: number;
};

export type MiniLangEditorHandle = { focusPosition: (position: SourcePosition) => void };

type Props = { value: string; onChange: (value: string) => void };

const miniLangHighlight = HighlightStyle.define([
  { tag: tags.keyword, class: "cm-keyword" },
  { tag: tags.typeName, class: "cm-typeName" },
  { tag: tags.function(tags.variableName), class: "cm-builtin" },
  { tag: tags.variableName, class: "cm-variableName" },
  { tag: tags.number, class: "cm-number" },
  { tag: tags.bool, class: "cm-bool" },
  { tag: tags.string, class: "cm-string" },
  { tag: tags.comment, class: "cm-comment" },
  { tag: tags.operator, class: "cm-operator" },
]);

export function codepointColumnToUtf16Offset(lineText: string, column: number): number {
  // MiniLang columns count Unicode code points; CodeMirror offsets count UTF-16 units.
  return Array.from(lineText).slice(0, Math.max(0, column - 1)).join("").length;
}

function positionOffset(view: EditorView, lineNumber: number, column: number): number {
  const safeLine = Math.max(1, Math.min(lineNumber, view.state.doc.lines));
  const line = view.state.doc.line(safeLine);
  return line.from + codepointColumnToUtf16Offset(line.text, column);
}

const MiniLangEditor = forwardRef<MiniLangEditorHandle, Props>(function MiniLangEditor(
  { value, onChange },
  forwardedRef,
) {
  const hostRef = useRef<HTMLDivElement>(null);
  const viewRef = useRef<EditorView | null>(null);
  const onChangeRef = useRef(onChange);
  onChangeRef.current = onChange;

  useImperativeHandle(forwardedRef, () => ({
    focusPosition(position) {
      const view = viewRef.current;
      if (!view) return;
      const from = positionOffset(view, position.start_line, position.start_column);
      const to = position.end_line && position.end_column
        ? positionOffset(view, position.end_line, position.end_column)
        : from;
      view.dispatch({ selection: { anchor: from, head: Math.max(from, to) }, scrollIntoView: true });
      view.focus();
    },
  }), []);

  useEffect(() => {
    if (!hostRef.current) return;
    const state = EditorState.create({
      doc: value,
      extensions: [
        lineNumbers(),
        highlightActiveLine(),
        highlightActiveLineGutter(),
        drawSelection(),
        history(),
        bracketMatching(),
        indentUnit.of("    "),
        keymap.of([...historyKeymap, indentWithTab]),
        miniLangLanguage,
        syntaxHighlighting(defaultHighlightStyle),
        syntaxHighlighting(miniLangHighlight),
        EditorView.lineWrapping,
        EditorView.updateListener.of((update) => {
          const userEdit = update.transactions.some((transaction) =>
            transaction.docChanged && transaction.annotation(Transaction.userEvent) !== undefined,
          );
          if (update.docChanged && userEdit) onChangeRef.current(update.state.doc.toString());
        }),
        EditorView.theme({
          "&": { height: "100%", fontSize: "14px" },
          ".cm-scroller": { overflow: "auto", fontFamily: "'Cascadia Code', Consolas, monospace" },
          ".cm-content": { padding: "18px 0", caretColor: "#9ee3bd" },
          ".cm-gutters": { backgroundColor: "#111a1f", color: "#61716e", border: "none" },
          ".cm-activeLine, .cm-activeLineGutter": { backgroundColor: "#202b30" },
        }),
      ],
    });
    const view = new EditorView({ state, parent: hostRef.current });
    view.contentDOM.setAttribute("aria-label", "MiniLang 源码编辑器");
    viewRef.current = view;
    return () => {
      view.destroy();
      viewRef.current = null;
    };
    // The editor instance stays stable; external value changes are applied below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const view = viewRef.current;
    if (!view || view.state.doc.toString() === value) return;
    view.dispatch({ changes: { from: 0, to: view.state.doc.length, insert: value } });
  }, [value]);

  return <div className="editor-host" ref={hostRef} />;
});

export default MiniLangEditor;
