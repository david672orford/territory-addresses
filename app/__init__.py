import csv
from io import StringIO
import os
import json
import sqlite3
import threading
from urllib.parse import parse_qs, urlencode

import jinja2
from markupsafe import Markup
from werkzeug.middleware.shared_data import SharedDataMiddleware

class Territory:
	def __init__(self, row):
		self.name = row["name"]
		self.city = row["city"]
		self.description = row["description"]

class SearchApp:
	# Columns to query
	result_keys = (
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
		"Date"
		)

	# SQL query (in the format required by Spatialite) to find the addresses within a polygon
	address_query = """
		SELECT addresses.rowid, {columns}, AsText(point) AS point from territories, addresses
			WHERE territories.name = ? and ST_Within(addresses.point, territories.border)
			AND addresses.rowid IN ( SELECT rowid FROM SpatialIndex WHERE f_table_name = 'addresses' AND search_frame = territories.border )
		""".format(columns=",".join(map(lambda i: 'addresses."%s" as "%s"' % (i,i), result_keys)))

	def __init__(self):
		self.DB_FILENAME = os.path.join(os.path.dirname(__file__), "../instance/territory-addresses.db")
		self.thread_data = threading.local()
		templates = os.path.join(os.path.dirname(__file__), "templates")
		self.jinja_env = jinja2.Environment(loader=jinja2.FileSystemLoader(templates), autoescape=True)
		self.jinja_env.filters["name_link"] = self.name_link
		self.jinja_env.filters["addr_link"] = self.addr_link

	def render_template(self, template_name, **context):
		template = self.jinja_env.get_template(template_name)
		return template.render(context)

	def name_link(self, row):
		return self.link(dict(
			name="%s %s" % (row["First Name"].split(" ")[0], row["Last Name"]),
			citystatezip="%s, %s" % (row["City"], row["State"]),
			rid="0x0"
			))

	def addr_link(self, row):
		return self.link(dict(
			streetaddress="%s %s" % (row["House Number"].split(" ")[0], row["Street"]),
			citystatezip="%s, %s" % (row["City"], row["State"])
			))

	def link(self, params):
		return Markup('<a href="https://www.truepeoplesearch.com/results?%s" target="_blank">' % urlencode(params))

	def __call__(self, environ, start_response):
		stderr = environ["wsgi.errors"]

		path = environ["PATH_INFO"]

		if path != "/" and path != "":
			print("Not found: %s" % path, file=stderr)
			start_response("404 Not Found", [])
			return ""

		# Connect to the database, if not connected already.
		cursor = getattr(self.thread_data, "cursor", None)
		if cursor is None:
			conn = sqlite3.connect(self.DB_FILENAME)
			conn.row_factory = sqlite3.Row
			conn.enable_load_extension(True)
			conn.load_extension("mod_spatialite")
			conn.enable_load_extension(False)
			cursor = conn.cursor()
			self.thread_data.cursor = cursor

		q = parse_qs(environ["QUERY_STRING"])
		#print("q=%s" % str(q), file=stderr)
		territory = q.get("territory",[None])[0]
		action = q.get("action",[None])[0]

		if action == "index":
			territory = None	

		# If no query, list the available territories and bail out.
		if territory is None:
			cursor.execute("SELECT name, description, city FROM territories ORDER BY name")
			territories = []
			for row in cursor:
				territories.append(Territory(row))
			text = self.render_template("index.html", territories=territories)
			start_response("200 OK", [ ("Content-Type", "text/html") ])
			return [text.encode("utf-8")]

		if action == "map":
			cursor.execute("SELECT AsGeoJSON(border) as border FROM territories WHERE name = ?", (territory,))
			row = cursor.fetchone()
			border = list(map(lambda p: [p[1], p[0]], json.loads(row["border"])["coordinates"][0]))

		else:
			border = None

		# Find the addresses within the territory's polygon
		cursor.execute(self.address_query, (territory,))

		# If the a list of selected rows was supplied, use it as a filter.
		if "selected" in q:
			selected = set(map(int, q["selected"]))
			if action in ("download", "print"):
				temp = []
				for row in cursor:
					if row["rowid"] in selected:
						temp.append(row)
				cursor = temp
		else:
			selected = []

		if action == "download":
			# Create a CSV file.
			out_buffer = StringIO()
			out = csv.DictWriter(out_buffer, fieldnames=self.result_keys, quoting=csv.QUOTE_ALL)
			out.writeheader()
			for row in cursor:
				row = dict(row)
				row.pop("rowid")
				row.pop("point")
				out.writerow(row)
		
			# Offer the CSV file as our response.
			start_response("200 OK", [
				("Content-Type", "text/csv"),
				("Content-Disposition", 'attachment; filename="territory-%s.csv"' % territory)
				])
			return [out_buffer.getvalue().encode("utf-8")]

		if action in ("table", "map", "print"):
			text = self.render_template("%s.html" % action,
				territory=territory,
				keys=self.result_keys,		# column names
				rows=cursor,				# addresses
				border=json.dumps(border),
				selected=selected
				)
			start_response("200 OK", [ ("Content-Type", "text/html") ])
			return [text.encode("utf-8")]

		start_response("301 Moved Permanently", [
			("Location", "/")
			])
		return []

app = SearchApp()
app = SharedDataMiddleware(app, {
    "/static": os.path.join(os.path.dirname(__file__), "static")
})

