import { StreamLanguage, type StreamParser, type StringStream } from "@codemirror/language";
import { tags } from "@lezer/highlight";

type MiniLangState = { blockComment: boolean };

const parser: StreamParser<MiniLangState> = {
  name: "minilang",
  tokenTable: {
    typeName: tags.typeName,
    bool: tags.bool,
    builtin: tags.function(tags.variableName),
  },
  startState: () => ({ blockComment: false }),
  token(stream: StringStream, state: MiniLangState) {
    if (state.blockComment) {
      if (stream.skipTo("*/")) {
        stream.match("*/");
        state.blockComment = false;
      } else {
        stream.skipToEnd();
      }
      return "comment";
    }
    if (stream.eatSpace()) return null;
    if (stream.match("//")) {
      stream.skipToEnd();
      return "comment";
    }
    if (stream.match("/*")) {
      state.blockComment = true;
      if (stream.skipTo("*/")) {
        stream.match("*/");
        state.blockComment = false;
      } else {
        stream.skipToEnd();
      }
      return "comment";
    }
    if (stream.match(/\d+/)) return "number";
    if (stream.match(/"/)) {
      let escaped = false;
      while (!stream.eol()) {
        const char = stream.next();
        if (!escaped && char === '"') break;
        escaped = !escaped && char === "\\";
        if (char !== "\\") escaped = false;
      }
      return "string";
    }
    if (stream.match(/[A-Za-z_][A-Za-z0-9_]*/)) {
      const word = stream.current();
      if (["int", "bool", "string", "void"].includes(word)) return "typeName";
      if (["if", "else", "while", "return"].includes(word)) return "keyword";
      if (["true", "false"].includes(word)) return "bool";
      if (word === "print") return "builtin";
      return "variableName";
    }
    if (stream.match(/(?:==|!=|<=|>=|&&|\|\||[+*/%<>=!\-])/)) return "operator";
    stream.next();
    return null;
  },
};

export const miniLangLanguage = StreamLanguage.define(parser);
