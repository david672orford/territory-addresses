#! /usr/bin/env python3
"""
This script starts the application under a standalone Werkzeug web server.
During testing you can run it like this:

  $ ./start --debug --localhost

Then connect to http://localhost:5000.

In the Docker container Gunicorn is used instead.
"""

from venv_tool import activate
activate()

from werkzeug.serving import run_simple
from argparse import ArgumentParser, RawDescriptionHelpFormatter
import logging

parser = ArgumentParser(
	description = __doc__,
	formatter_class = RawDescriptionHelpFormatter,
	)
parser.add_argument("--debug", action="store_true", help="Disable authentication, increase log level")
parser.add_argument("--use-reloader", action="store_true", help="Monitor code for changes")
parser.add_argument("--livereload", action="store_true")
parser.add_argument("--listen-addr", default="127.0.0.1", help="IP address of HTTP server")
parser.add_argument("--listen-port", type=int, default=5000, help="TCP port of HTTP server")
options = parser.parse_args()

if options.debug:
	from app import app
else:
	from app.production import app

logging.basicConfig(
	level=logging.DEBUG if options.debug else logging.INFO,
	format="%(asctime)s:%(levelname)s:%(name)s:%(message)s",
	datefmt="%Y-%m-%d %H:%M:%S",
	)

if options.livereload:
	from livereload import Server
	app.debug = True
	server = Server(app.wsgi_app)
	server.watch("app")
	server.serve(
		host = options.listen_addr,
		port = options.listen_port,
		)
else:
	run_simple(
		options.listen_addr, options.listen_port,
		app,
		threaded=True,
		use_reloader = options.use_reloader,
		)
