# Territory Search

This is a very simple web app for extracting geographic excerpts from geocoded
address data. It uses:

* Jinja2 for templating
* Openstreetmap for map tiles
* LeafletJS for slippy map
* Sqlite with Spatiallite for the geographic database

## db\_loader.py

* Loads the excerpt polygons from territory-borders.geojson
* Loads addresses from the CSV files named on the command line
* Saves everything into instance/search.db

## start.py

Run the web app in standalone mode for testing

