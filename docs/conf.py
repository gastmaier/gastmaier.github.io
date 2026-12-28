project = 'Public notes'
description = 'Useful toughts and prayers about stuff'
author = 'Jorge Marques'
language = 'en'

extensions = ['adi_doctools']
needs_extensions = {'adi_doctools': '0.5'}
exclude_patterns = ['_build', 'Thumbs.db', '.DS_Store']
source_suffix = '.rst'
core_repo = True

html_theme = 'harmonic'
html_static_path = ['_static']
html_css_files = ['header.css', 'site.css']
html_theme_options = {
    "standalone": True,
}
