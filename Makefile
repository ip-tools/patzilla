#VERSION := $(shell cat patzilla/version.py | awk '{ print $$3 }' | tr -d "'")
#$(error VERSION=$(VERSION))

$(eval venvpath     := .venv)
$(eval pip          := $(venvpath)/bin/pip)
$(eval twine        := $(venvpath)/bin/twine)
$(eval python       := $(venvpath)/bin/python)
$(eval pserve       := $(venvpath)/bin/pserve)
$(eval pytest       := $(venvpath)/bin/pytest)
$(eval bumpversion  := $(venvpath)/bin/bumpversion)
$(eval fab          := $(venvpath)/bin/fab)
$(eval yarn         := $(venvpath)/bin/yarn)
$(eval npx          := $(venvpath)/bin/npx)
$(eval ty           := $(venvpath)/bin/ty)
$(eval pyproject-fmt := $(venvpath)/bin/pyproject-fmt)


setup: setup-py

jswatch:
	NODE_OPTIONS=--openssl-legacy-provider npx yarn watch

pywatch:
	HUPPER_DEFAULT_MONITOR=hupper.watchdog.WatchdogFileMonitor $(pserve) --reload patzilla/config/development-local.ini


js:
	# url cleaner
	npx uglifyjs \
		patzilla/navigator/templates/urlcleaner.js \
		--mangle --compress \
		> patzilla/navigator/templates/urlcleaner.min.js

	-git diff --quiet --exit-code || git commit \
		patzilla/navigator/templates/urlcleaner.min.js \
		-uno --untracked-files=no \
		--message='release: minify javascript resources'

js-release: js
	@echo ------------------------------------------
	@echo Bundling Javascript/CSS resources.
	@echo This might take a while, please stay patient...
	@echo ------------------------------------------
	NODE_OPTIONS=--openssl-legacy-provider npx yarn release


sdist:
	$(python) setup.py sdist

upload-legacy:
	rsync -auv ./dist/PatZilla-* ${PATZILLA_HOST}:~/install/patzilla/

upload-pypi:
	@echo ------------------------------------------
	@echo Uploading Python package to PyPI.
	@echo This might take a while, please stay patient...
	@echo ------------------------------------------

	$(eval filename := "dist/patzilla-*.tar.gz")
	@echo Uploading '$(filename)' to PyPI
	$(twine) upload --skip-existing $(filename)

# $(eval version  := $(shell cat setup.py | grep "version='" | sed -rn "s/.*version='(.+?)'.*/\1/p"))
# $(eval filename := "dist/patzilla-$(version).tar.gz")

# Setup Python virtualenv.
setup-virtualenv:
	@test -e $(python) || virtualenv --python=python3 $(venvpath)

setup-py: setup-virtualenv
	$(pip) install --editable=.[test]
	$(pip) install --requirement requirements-dev.txt

setup-test: setup-py

setup-deployment:
	$(pip) install --requirement requirements-deploy.txt

setup-release:
	$(pip) install --requirement requirements-release.txt

install: setup-deployment
	@# make install target=patoffice version=0.29.0
	$(fab) install:target=$(target),version=$(version)

#package-and-install: sdist upload install

bumpversion:
	$(bumpversion) $(bump)

push:
	git push && git push --tags

#release:
#	$(MAKE) js && $(MAKE) bumpversion bump=$(bump) && $(MAKE) push

release: setup-release js-release bumpversion push sdist upload-pypi

install-nginx-auth:
	fab upload_nginx_auth

check: lint test

lint:
	@$(ty) check

test:
	@$(pytest) $(options)

test-coverage:
	@$(MAKE) test options="$(options) --cov --no-cov-on-fail --cov-report=term-missing --cov-report=xml"

test-parallel:
	@$(pytest) $(options) --numprocesses=auto

test-ui:
	yarn playwright install --with-deps chromium
	NODE_OPTIONS=--openssl-legacy-provider yarn test:browser

test-nginx:
	cd nginx-auth; luarocks make
	cd nginx-auth; luatest --verbose --no-capture

test-nginx-coverage:
	cd nginx-auth; luarocks make
	cd nginx-auth; luatest --verbose --no-capture --cov=lua
	cd nginx-auth; lcov -l lcov.info

format:
	@$(pyproject-fmt) --keep-full-version pyproject.toml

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
	sloccount patzilla
	sloccount patzilla-ui/{access,common,lib,navigator}

genlicenses:
	$(pip) install third-party-license-file-generator
	$(pip) freeze > /tmp/requirements.txt
	$(python) -m third_party_license_file_generator \
	    --requirements-path /tmp/requirements.txt --python-path $(python) \
	    --permit-gpl --permit-commercial \
	    --output-file licenses-backend.txt
	npx yarn licenses generate-disclaimer > licenses-frontend.txt

clear-cache:
	mongo beaker --eval 'db.dropDatabase();'

docs-virtualenv:
	$(eval venvpath := ".venv")
	@test -e $(venvpath)/bin/python || `command -v virtualenv` --python=`command -v python2` $(venvpath)
	@$(venvpath)/bin/pip --quiet install --requirement requirements-docs.txt

docs-html: docs-virtualenv
	$(eval venvpath := ".venv")
	touch docs/index.rst
	export SPHINXBUILD="`pwd`/$(venvpath)/bin/sphinx-build"; cd docs; make html

docs-linkcheck: docs-virtualenv
	$(eval venvpath := ".venv")
	export SPHINXBUILD="`pwd`/$(venvpath)/bin/sphinx-build"; cd docs; make linkcheck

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
