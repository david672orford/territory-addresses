#! /usr/bin/python3
# db_loader.py
# Create the database

import os, sys
import glob
import csv
import sqlite3
from collections import OrderedDict
import json

db_filename = "instance/search.db"
print("Creating database %s..." % db_filename)
if not os.path.exists("instance"):
	os.mkdir("instance")
if os.path.exists(db_filename):
	os.unlink(db_filename)
conn = sqlite3.connect(db_filename)
conn.enable_load_extension(True)
conn.load_extension("mod_spatialite")
conn.enable_load_extension(False)
cursor = conn.cursor()

print("Initializing spatial extensions...")
cursor.execute("SELECT InitSpatialMetaData(1)")

# Rows in CSV files
row_names = (
        "Last Name",
        "First Name",
        "House Number",
        "Apartment Number",
        "Street",
        "City",
        "State",
        "ZIP",
        "Phone Number",
        "Source",
        "Date",
		"Latitude",
		"Longitude"
		)

# Without Latitude and Longitude
row_names_short = row_names[:-2]

print("Creating address table...")
cursor.execute("CREATE TABLE addresses ( %s )" % (",".join(map(lambda i: '"%s"' % i, row_names_short))))
cursor.execute("SELECT AddGeometryColumn('addresses', 'point', 4326, 'POINT', 'XY', 1)")

insert_query = "INSERT INTO addresses ( %s, point ) values ( %s, GeometryFromText(?, 4326) )" % (",".join(map(lambda i: '"%s"' % i, row_names_short)), ",".join(("?",) * len(row_names_short)))

for filename in sys.argv[1:]:
	print("Importing %s..." % filename)
	assert filename.endswith(".csv")
	cursor.execute("BEGIN TRANSACTION")
	with open(filename, "r") as filehandle:
		count = 1
		for row in csv.reader(filehandle):
			if count == 1:
				assert(tuple(row) == row_names), "%s vs %s" % (str(tuple(row)), str(row_names))
			elif row[-2] != "" and row[-1] != "":
				cursor.execute( insert_query, row[:-2] + ['POINT(%f %f)' % (float(row[-1]), float(row[-2]))] )
			count += 1
	conn.commit()
	print(" %d records" % count)

print("Indexing...")
cursor.execute("SELECT CreateSpatialIndex('addresses', 'point')")
conn.commit()

print("Creating territory table...")
cursor.execute("CREATE TABLE territories ( name, description, city )")
cursor.execute("SELECT AddGeometryColumn('territories', 'border', 4326, 'Polygon', 'XY', 1)")

with open("territory-borders.geojson" % DATADIR, "r", encoding="utf-8") as filehandle:
	territories = json.load(filehandle)

assert territories["type"] == "FeatureCollection"
for feature in territories["features"]:
	assert feature["type"] == "Feature"
	properties = feature["properties"]
	assert feature["geometry"]["type"] == "GeometryCollection"
	border = feature["geometry"]["geometries"][0]
	assert border["type"] == "Polygon"
	rigid_geometry = json.dumps(OrderedDict((       # Spatialite's GeomFromGeoJSON() cares about order!
		("type", border["type"]),
		("crs", OrderedDict((("type","name"), ("properties",{"name":"EPSG:4326"})))),
		("coordinates", border["coordinates"])
		)))
 
	cursor.execute(
		"INSERT INTO territories ( name, description, city, border ) VALUES ( ?, ?, ?, GeomFromGeoJSON(?) )",
		(properties['name'], properties['description'], properties['addr:city'], rigid_geometry)
		)

cursor.execute("SELECT CreateSpatialIndex('territories', 'border')")
conn.commit()

print("Done.")
