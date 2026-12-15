$(eval venvpath     := .venv)
$(eval pip          := $(venvpath)/bin/pip)
$(eval poe          := $(venvpath)/bin/poe)
$(eval python       := $(venvpath)/bin/python)
$(eval inv          := $(venvpath)/bin/inv)
$(eval yarn         := $(venvpath)/bin/yarn)
$(eval npx          := $(venvpath)/bin/npx)
$(eval python       := $(venvpath)/bin/python)


js:
	# url cleaner
	npx uglifyjs \
		src/patzilla/navigator/templates/urlcleaner.js \
		--mangle --compress \
		> src/patzilla/navigator/templates/urlcleaner.min.js

	-git diff --quiet --exit-code || git commit \
		src/patzilla/navigator/templates/urlcleaner.min.js \
		-uno --untracked-files=no \
		--message='release: minify javascript resources'

setup-deployment:
	$(pip) install --requirement requirements-deploy.txt

setup-release:
	$(pip) install --editable='.[release]'

install: setup-deployment
	@# make install target=patoffice version=0.29.0
	$(inv) -c fabfile install --target=$(target) --version=$(version)

tag:
	@if test -z "$(version)"; then echo "ERROR: 'version' not set"; exit 1; fi
	git tag $(version)

push:
	git push && git push --tags

release: setup-release
	$(poe) package-js
	$(MAKE) tag
	$(MAKE) push
	$(poe) package-py
	$(poe) upload-pypi

install-nginx-auth:
	$(inv) -c fabfile upload-nginx-auth

test-nginx:
	cd nginx-auth; luarocks make
	cd nginx-auth; luatest --verbose --no-capture

test-nginx-coverage:
	cd nginx-auth; luarocks make
	cd nginx-auth; luatest --verbose --no-capture --cov=lua
	cd nginx-auth; lcov -l lcov.info

# --all-modules
# --traverse-namespace
# --doctest-options=doctestencoding=utf-8,+ELLIPSIS,+NORMALIZE_WHITESPACE,+REPORT_UDIFF
#                                   +REPORT_ONLY_FIRST_FAILURE
# --nocapture
# --nologcapture

nginx:
	nginx -c `pwd`/nginx-auth/etc/nginx.conf -g "daemon off; error_log /dev/stdout info;"

nginx-start: nginx

mongodb:
	mkdir -p ./var/lib/mongodb
	docker run -it --rm --publish=27017:27017 --volume ${PWD}/var/lib/mongodb:/data/db docker.io/mongo:9

mongodb-start: mongodb

mongodb-sip-export:
	mkdir -p var/tmp/mongodb
	mongoexport --db patzilla_development --collection sip_country > var/tmp/mongodb/sip_country.mongodb
	mongoexport --db patzilla_development --collection sip_ipc_class > var/tmp/mongodb/sip_ipc_class.mongodb
	mongoexport --db patzilla_development --collection sip_cpc_class > var/tmp/mongodb/sip_cpc_class.mongodb

mongodb-sip-import:
	mongoimport --db patzilla_development --collection sip_country < var/tmp/mongodb/sip_country.mongodb
	mongoimport --db patzilla_development --collection sip_ipc_class < var/tmp/mongodb/sip_ipc_class.mongodb
	mongoimport --db patzilla_development --collection sip_cpc_class < var/tmp/mongodb/sip_cpc_class.mongodb

sloccount:
	sloccount src/patzilla
	sloccount src/patzilla-ui/{access,common,lib,navigator}

genlicenses:
	$(pip) install third-party-license-file-generator
	$(pip) freeze > /tmp/requirements.txt
	$(python) -m third_party_license_file_generator \
	    --requirements-path /tmp/requirements.txt --python-path $(python) \
	    --permit-gpl --permit-commercial \
	    --output-file licenses-backend.txt
	$(yarn) licenses generate-disclaimer --production --recursive > licenses-frontend.txt

clear-cache:
	mongo beaker --eval 'db.dropDatabase();'

pdf-EP666666:
	/usr/local/bin/wkhtmltopdf \
		--no-stop-slow-scripts --debug-javascript \
		--print-media-type \
		--page-size A4 --orientation portrait --viewport-size 1024 \
		'http://localhost:6543/navigator?query=pn%3DEP666666&mode=print' var/tmp/patzilla-EP666666.pdf
	# --zoom 0.8

pdf-mammut:
	/usr/local/bin/wkhtmltopdf \
		--no-stop-slow-scripts \
		--print-media-type \
		--page-size A4 --orientation portrait --viewport-size 1024 \
		'http://localhost:6543/navigator?query=pa=mammut&mode=print' var/tmp/patzilla-mammut.pdf

	#	--debug-javascript \


# ==========================================
#           ptrace.getkotori.org
# ==========================================

# Don't commit media assets (screenshots, etc.) to the repository.
# Instead, upload them to https://ptrace.getkotori.org/
ptrace_target := www-data@ptrace.ip-tools.org:/srv/www/organizations/ip-tools/ptrace.ip-tools.org/htdocs/
ptrace_http   := https://ptrace.ip-tools.org/
ptrace: check-ptrace-options
	$(eval prefix := $(shell gdate --iso-8601))
	$(eval name   := $(shell basename $(source)))
	$(eval id     := $(prefix)_$(name))

	@# debugging
	@#echo "name: $(name)"
	@#echo "id:   $(id)"

	@scp '$(source)' '$(ptrace_target)$(id)'

	$(eval url    := $(ptrace_http)$(id))
	@echo "Access URL: $(url)"

check-ptrace-options:
	@if test "$(source)" = ""; then \
		echo "ERROR: 'source' not set"; \
		exit 1; \
	fi
