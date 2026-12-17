# shellcheck shell=sh
# Rescue menu on the terminal of the round display, right after the login.
if [ "$(tty 2>/dev/null)" = /dev/tty8 ] && [ -x /usr/local/sbin/charmlab-rescue ]; then
  menu() {
    /usr/local/sbin/charmlab-rescue menu
    # 10: "Terminal" was chosen; anything else logs out
    [ $? -eq 10 ] || exit
    echo "Type menu to come back"
  }
  menu
fi
