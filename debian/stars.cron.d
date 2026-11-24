# /etc/cron.d/stars — Software Heritage checker
SHELL=/bin/sh
PATH=/usr/local/sbin:/usr/local/bin:/sbin:/bin:/usr/sbin:/usr/bin

0 * * * * stars cd /opt/stars && . /etc/stars/stars.conf && /opt/stars/venv/bin/python scripts/swh_checker.py >>/var/log/stars-swh.log 2>&1
