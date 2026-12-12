"""
Sends ONE test email through Buttondown, only if the list has exactly one confirmed subscriber
(so nobody but the owner gets it), then deletes it from the public archive once it's sent.
Run manually from GitHub Actions ("Send test email"). Prints counts only, never addresses,
because Actions logs of a public repo are public.
"""

import collections
import sys
import time

from update_data import buttondown, SITE_URL, BD_KEY


def main():
    if not BD_KEY:
        sys.exit("No BUTTONDOWN_API_KEY secret.")
    subs = buttondown("GET", "/subscribers")
    results = subs.get("results", [])
    kinds = collections.Counter(s.get("type") or s.get("subscriber_type") or "?" for s in results)
    print("subscribers by type:", dict(kinds), "total:", subs.get("count", len(results)))
    inactive = {"unactivated", "removed", "unsubscribed", "blocked", "spammy", "complained", "undeliverable"}
    would_receive = sum(n for k, n in kinds.items() if k not in inactive)
    if kinds.get("regular", 0) != 1 or would_receive != 1:
        sys.exit("Not sending: the list must have exactly one confirmed subscriber (you).")

    email = buttondown(
        "POST",
        "/emails",
        {
            "subject": "Test: Dhaka Ticket Watch alerts are working",
            "body": "\n".join(
                [
                    "This is a one-off **test** of the ticket alerts.",
                    "",
                    "When Avengers: Doomsday or Dune: Part Three tickets go on sale at Star Cineplex, "
                    "you'll get an email like this one with the branches and showtimes.",
                    "",
                    f"Live showtimes: {SITE_URL}",
                    "",
                    "If this landed in Spam or Promotions, mark it \"Not spam\" and add the sender to your contacts.",
                ]
            ),
            "status": "about_to_send",
        },
        {"X-Buttondown-Live-Dangerously": "true"},
    )
    eid = email.get("id")
    print("created email, status:", email.get("status"))
    if not eid:
        sys.exit("No email id returned.")
    status = email.get("status")
    for _ in range(36):  # up to ~6 minutes
        if status in ("sent", "imported"):
            break
        time.sleep(10)
        status = buttondown("GET", f"/emails/{eid}").get("status")
        print("status:", status)
    if status == "sent":
        buttondown("DELETE", f"/emails/{eid}")
        print("sent, and removed from the public archive")
    else:
        print("not marked sent yet; leaving it in place (check Buttondown > Emails)")


if __name__ == "__main__":
    main()
