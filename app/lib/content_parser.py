import re

from app.lib.abbreviations import abbreviations


def replace_footnotes(html):
    return re.sub(
        r'<footnote[^>]*id="([\w\d\-]+)"[^>]*>\s*\[([\w\d]+)\]\s*</footnote>',
        r'<sup data-footnoteid="\g<1>"><a href="#footnote-\g<1>" class="tna-footnote" title="Footnote \g<2>">[\g<2>]</a></sup>',
        html,
    )


def add_abbreviations(html):
    for item in abbreviations:
        html = re.sub(
            rf"([\s>'‘“\"\(]){item[0]}([\s,;:<'’”\"\.\\/)])",
            r"\g<1>" + f'<abbr title="{item[1]}">{item[0]}</abbr>' r"\g<2>",
            html,
        )
    return html
