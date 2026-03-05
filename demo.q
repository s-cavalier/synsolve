\item Consider this code
\begin{verbatim}
a = [1, 2]
b = a
c = a + [3]
b.append(4)
\end{verbatim}

After the code above is executed, which of the following expressions evaluate to \code{True}?
Circle those expression(s).

\begin{tabular}{ll}
(a) \code{a == [1, 2, 4]} &
(b) \code{b == [1, 2, 4]} \\[6pt]
(c) \code{c == [1, 2, 3]} &
(d) \code{id(a) == id(b)} \\[6pt]
(e) \code{id(a) == id(c)} &
(f) \code{len(a) == len(c)} \\[6pt]
\end{tabular}

\begin{AnswerArea}
\vspace{1.3in}
\end{AnswerArea}

\solution{%
\textcolor{red}{Correct answers: A, B, C, D}

\textcolor{red}{Explanation:}
\code{b = a} makes \code{a} and \code{b} refer to the same list, so \code{b.append(4)} mutates that shared list, giving \code{a == b == [1, 2, 4]}.
\code{c = a + [3]} creates a \emph{new} list at that moment (before the append), so \code{c == [1, 2, 3]} and it does not share identity with \code{a}.
Also \code{len(a) = 3} while \code{len(c) = 3}, so (f) is true as well.%
}

