# social/urls.py
from django.urls import path
from . import views

app_name = "social"

urlpatterns = [
    # --- Notifications (JSON) ---
    path("notifications/", views.notifications_list, name="notifications_list"),
    path("notifications/count/", views.notifications_count, name="notifications_count"),
    path("notifications/mark-read/", views.notifications_mark_read, name="notifications_mark_read"),

    # --- Activity feed (JSON) ---
    path("feed/", views.activity_feed, name="activity_feed"),

    # --- Follows / reactions / safety / reports (JSON) ---
    path("follow/", views.follow_user_api, name="follow_user_api"),
    path("unfollow/", views.unfollow_user_api, name="unfollow_user_api"),
    path("like/", views.like_api, name="like_api"),
    path("unlike/", views.unlike_api, name="unlike_api"),
    path("bookmark/", views.bookmark_api, name="bookmark_api"),
    path("unbookmark/", views.unbookmark_api, name="unbookmark_api"),
    path("mute/", views.mute_user_api, name="mute_user_api"),
    path("unmute/", views.unmute_user_api, name="unmute_user_api"),
    path("block/", views.block_user_api, name="block_user_api"),
    path("unblock/", views.unblock_user_api, name="unblock_user_api"),
    path("report/", views.report_content_api, name="report_content_api"),

    # --- Public profile follow (HTML) + follow status/toggle (JSON) ---
    path("p/<slug:slug>/follow/",   views.follow_by_slug,   name="follow_by_slug"),
    path("p/<slug:slug>/unfollow/", views.unfollow_by_slug, name="unfollow_by_slug"),
    path("api/p/<slug:slug>/follow/status/", views.follow_status_api, name="follow_status_api"),
    path("api/p/<slug:slug>/follow/toggle/", views.follow_toggle_api, name="follow_toggle_api"),

    # --- Followers / Following lists (HTML) ---
    path("p/<slug:slug>/followers/", views.followers_list,  name="followers_list"),
    path("p/<slug:slug>/following/", views.following_list,  name="following_list"),

    # --- “Message this user” shortcut (HTML) ---
    # Prefills compose with ?to=<slug>, respecting recipient preferences.
    path("p/<slug:slug>/message/", views.compose_to_slug, name="compose_to_slug"),

    # --- Mailbox hub (HTML) ---
    path("messages/", views.messages_inbox, name="messages_inbox"),       # landing = Inbox
    path("messages/mailbox/", views.messages_inbox, name="messages_home"), # alias for “Messaging Hub”

    # --- Mailbox sections (HTML) ---
    path("messages/sent/",  views.messages_sent,  name="messages_sent"),
    path("messages/trash/", views.messages_trash, name="messages_trash"),

    # --- Compose / Thread (HTML) ---
    path("messages/compose/",                 views.messages_compose,                name="messages_compose"),
    path("messages/thread/<int:thread_id>/",  views.messages_thread,                 name="messages_thread"),
    path("messages/thread/<int:thread_id>/archive-toggle/", views.messages_thread_archive_toggle, name="messages_thread_archive_toggle"),
    path("messages/thread/<int:thread_id>/trash/",          views.messages_thread_trash,         name="messages_thread_trash"),
    path("messages/thread/<int:thread_id>/restore/",        views.messages_thread_restore,       name="messages_thread_restore"),
    path("messages/thread/<int:thread_id>/delete/",         views.messages_thread_delete_hard,   name="messages_thread_delete_hard"),

    # --- Address Book + Crew search ---
    path("messages/address-book/", views.messages_address_book, name="messages_address_book"),
    path("api/crew/search/",       views.crew_search_api,       name="crew_search_api"),
]