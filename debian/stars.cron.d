# /etc/cron.d/stars — Software Heritage checker
SHELL=/bin/sh
PATH=/usr/local/sbin:/usr/local/bin:/sbin:/bin:/usr/sbin:/usr/bin

0 * * * * stars cd /opt/stars && . /etc/stars/stars.conf && export PYTHONPATH STARS_SECRET_KEY STARS_DATA_DIR STARS_DATABASE EXPORT_PATH SWH_API_TOKEN && python3 scripts/swh_checker.py >>/var/log/stars-swh.log 2>&1
