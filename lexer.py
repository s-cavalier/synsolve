import re
from dataclasses import dataclass

class Lexer:
    TOKEN_REGEX = {
        "ENV_BEGIN" : r'\\begin\{[A-Za-z]+\}',
        "ENV_END" : r'\\end\{[A-Za-z]+\}',
        "COMMAND" : r'\\[a-zA-Z]+|\\.',
        "LBRACE" : r'\{',
        "RBRACE" : r'\}',
        "LBRACKET" : r'\[',
        "RBRACKET" : r'\]',
        "WHITESPACE" : r'\s+',
        "TEXT" : r"[^\\{}\[\]]+"
    }

    RAW_ENVS = {"verbatim"}

    BUF_SIZE = 4096

    @dataclass
    class Token:
        type: str
        value: str
        line: str
        col: str

    def __init__(self, file: str):
        self.file_loc = file
        self.text_buf = None
        self.buffer = ""
        self.ptr = 0
        self.line = 1
        self.col = 1
        self.eof = False

        self.mode = "NORMAL"
        self.raw_env = None

        self.master_pattern = re.compile(
            "|".join(
                f"(?P<{name}>{pattern})"
                for name, pattern in self.TOKEN_REGEX.items()
            )
        )

    def __enter__(self):
        self.text_buf = open(self.file_loc, 'r')
        self.buffer = ""
        self.ptr = 0
        self.line = 1
        self.col = 1
        self.eof = False
        self.mode = "NORMAL"
        self.raw_env = None
        self._fill_buffer()
        return self
    
    def __exit__(self, _, _1, _2):
        self.text_buf.close()

    def _fill_buffer(self):
        if self.eof: return
        chunk = self.text_buf.read(self.BUF_SIZE)
        if chunk == "": self.eof = True
        else: self.buffer += chunk

    def _compact_buffer(self):
        if self.ptr > 0:
            self.buffer = self.buffer[self.ptr:]
            self.ptr = 0

    def _update_position(self, text):
        start_line = self.line
        start_col = self.col

        lines = text.split('\n')
        if len(lines) > 1:
            self.line += len(lines) - 1
            self.col = len(lines[-1]) + 1
        else:
            self.col += len(text)

        return start_line, start_col

    def extract_token(self):
        while True:
            if self.ptr >= len(self.buffer):
                if self.eof: return None
                self._compact_buffer()
                self._fill_buffer()
                if self.ptr >= len(self.buffer): return None

            if self.mode == "RAW":
                end_pattern = rf'\\end\{{{self.raw_env}\}}'
                m = re.search(end_pattern, self.buffer[self.ptr:])
                if not m:
                    if not self.eof:
                        self._compact_buffer()
                        self._fill_buffer()
                        continue
                    raise SyntaxError(f"Unterminated {self.raw_env}")

                abs_start = self.ptr
                abs_end = self.ptr + m.start()

                raw_text = self.buffer[abs_start:abs_end]
                start_line, start_col = self._update_position(raw_text)
                self.ptr = abs_end

                if raw_text: return self.Token("RAW_TEXT", raw_text, start_line, start_col)

                end_match = re.match(end_pattern, self.buffer[self.ptr:])
                token_value = end_match.group()
                start_line, start_col = self._update_position(token_value)
                self.ptr += len(token_value)

                self.mode = "NORMAL"
                self.raw_env = None

                return self.Token("ENV_END", token_value, start_line, start_col)

            match = self.master_pattern.match(self.buffer, self.ptr)

            if not match:
                if not self.eof:
                    self._compact_buffer()
                    self._fill_buffer()
                    continue
                raise SyntaxError(
                    f"Unexpected character '{self.buffer[self.ptr]}' "
                    f"at line {self.line}, column {self.col}"
                )

            token_type = match.lastgroup
            token_value = match.group(token_type)

            if match.end() == len(self.buffer) and not self.eof:
                self._compact_buffer()
                self._fill_buffer()
                continue

            start_line, start_col = self._update_position(token_value)
            self.ptr = match.end()

            if token_type == "WHITESPACE":
                continue

            if token_type == "ENV_BEGIN":
                env_name = re.match(r'\\begin\{([A-Za-z]+)\}', token_value).group(1)
                if env_name in self.RAW_ENVS:
                    self.mode = "RAW"
                    self.raw_env = env_name

            return self.Token(token_type, token_value, start_line, start_col)

with Lexer('demo.q') as lex:
    while True: 
        tok = lex.extract_token()
        if tok is None: break
        print(tok)