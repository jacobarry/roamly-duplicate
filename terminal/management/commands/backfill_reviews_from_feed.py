# terminal/management/commands/backfill_reviews_from_feed.py
from __future__ import annotations

from datetime import timedelta
from typing import Iterable, Tuple

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from terminal.models import FeedItem
from reviews.models import Review

# Try to use your mapping helpers; fall back to a minimal mapping if missing.
try:
    from terminal.signals import _map_feeditem_to_review_kwargs, SYNCABLE_TYPES  # noqa: F401
except Exception:
    SYNCABLE_TYPES = ("moment", "tip", "trip", "question")

    def _map_feeditem_to_review_kwargs(item: FeedItem) -> dict:
        """
        Fallback mapping: adjust to your Review schema.
        """
        # Map FeedItem fields into your Review model fields.
        # If your Review uses different field names, update below.
        return {
            "user": item.user,
            "category_id": None,            # set a sensible default or infer
            "place_name": (item.title or "Untitled"),
            "city_state_country": "",       # fill or infer if you can
            "content": (item.content or ""),
            "photo": getattr(item, "photo", None),
            # Optionally seed coordinates / status, etc.
        }


def chunked(qs, size: int) -> Iterable[Tuple[int, list[FeedItem]]]:
    """
    Yield (index, list_of_items) in chunks to keep transactions small.
    """
    buf: list[FeedItem] = []
    idx = 0
    for obj in qs.iterator(chunk_size=max(100, size)):
        buf.append(obj)
        if len(buf) >= size:
            yield idx, buf
            buf = []
            idx += 1
    if buf:
        yield idx, buf


class Command(BaseCommand):
    help = "Create/link Reviews for existing FeedItems of syncable types."

    def add_arguments(self, parser):
        parser.add_argument(
            "--since-days",
            type=int,
            default=None,
            help="Only backfill items created within the last N days.",
        )
        parser.add_argument(
            "--limit",
            type=int,
            default=None,
            help="Process at most this many feed items.",
        )
        parser.add_argument(
            "--chunk",
            type=int,
            default=500,
            help="Chunk size per transaction (default: 500).",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Simulate without writing to the database.",
        )
        parser.add_argument(
            "--verbose-mapping",
            action="store_true",
            help="Print mapping details for the first few items.",
        )

    def handle(self, *args, **opts):
        since_days = opts.get("since_days")
        limit = opts.get("limit")
        chunk_size = max(1, int(opts.get("chunk") or 500))
        dry_run = bool(opts.get("dry_run"))
        verbose_map = bool(opts.get("verbose_mapping"))

        qs = FeedItem.objects.filter(type__in=SYNCABLE_TYPES, review__isnull=True).select_related("user")

        if since_days:
            cutoff = timezone.now() - timedelta(days=since_days)
            qs = qs.filter(created_at__gte=cutoff)

        total_candidates = qs.count()
        if not total_candidates:
            self.stdout.write(self.style.SUCCESS("No FeedItems require backfill."))
            return

        if limit:
            qs = qs.order_by("-created_at")[:limit]

        self.stdout.write(
            f"Backfilling FeedItems → Reviews "
            f"(syncable types={list(SYNCABLE_TYPES)}, candidates={total_candidates}, "
            f"processing={qs.count()}, chunk={chunk_size}, dry_run={dry_run})"
        )

        created = 0
        examined = 0
        printed_examples = 0

        for _, batch in chunked(qs, chunk_size):
            # Keep each chunk within its own transaction for safety
            if dry_run:
                # No writes; just exercise the mapping
                for item in batch:
                    examined += 1
                    data = _map_feeditem_to_review_kwargs(item)
                    if verbose_map and printed_examples < 5:
                        self.stdout.write(self.style.NOTICE(f"[example] FeedItem#{item.id} → {data}"))
                        printed_examples += 1
                continue

            try:
                with transaction.atomic():
                    for item in batch:
                        examined += 1
                        data = _map_feeditem_to_review_kwargs(item)

                        # Basic sanity checks—catch schema mismatches early
                        if "user" not in data:
                            raise CommandError(
                                f"Mapping missing 'user' for FeedItem#{item.id}: {data}"
                            )
                        # If your Review has required fields, assert them here:
                        # for key in ("place_name", "city_state_country", "content"):
                        #     if not data.get(key):
                        #         self.stdout.write(self.style.WARNING(
                        #             f"FeedItem#{item.id}: '{key}' missing; setting safe default."
                        #         ))
                        #         data.setdefault(key, "")

                        rv = Review.objects.create(**data)
                        item.review = rv
                        item.save(update_fields=["review"])
                        created += 1
            except Exception as e:
                # Log the chunk error and continue with other chunks
                self.stderr.write(self.style.ERROR(f"Chunk failed: {e!r}"))
                # Depending on your tolerance, either continue or raise:
                # raise

        if dry_run:
            self.stdout.write(self.style.SUCCESS(
                f"[DRY RUN] Examined {examined} items; would create {examined} reviews."
            ))
        else:
            self.stdout.write(self.style.SUCCESS(
                f"Done. Examined {examined} items, created {created} reviews."
            ))