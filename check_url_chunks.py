
from app.vector_db.vector_store import get_qdrant_client, COLLECTION_NAME

client = get_qdrant_client()

target = "codewithharry.com"

offset = None
matches = []

while True:
    points, next_offset = client.scroll(
        collection_name=COLLECTION_NAME,
        limit=100,
        offset=offset,
        with_payload=True,
        with_vectors=False
    )

    for point in points:
        metadata = point.payload.get("metadata", {})
        source = metadata.get("source", "")

        if target in source.lower():
            matches.append((point.id, source))

    if next_offset is None:
        break

    offset = next_offset

print("\nTotal matching chunks:", len(matches))

unique_sources = sorted(set(source for _, source in matches))

print("\nUnique URLs:", len(unique_sources))

for source in unique_sources:
    count = sum(1 for _, item_source in matches if item_source == source)
    print(f"{count} chunks: {source}")

# deletion
# from qdrant_client import models
# from app.vector_db.vector_store import get_qdrant_client, COLLECTION_NAME

# client = get_qdrant_client()

# target = "codewithharry.com"

# offset = None
# point_ids = []
# unique_sources = set()

# # First, collect all matching point IDs.
# while True:
#     points, next_offset = client.scroll(
#         collection_name=COLLECTION_NAME,
#         limit=100,
#         offset=offset,
#         with_payload=True,
#         with_vectors=False
#     )

#     for point in points:
#         metadata = point.payload.get("metadata", {})
#         source = metadata.get("source", "")

#         if target in source.lower():
#             point_ids.append(point.id)
#             unique_sources.add(source)

#     if next_offset is None:
#         break

#     offset = next_offset

# print("Collection:", COLLECTION_NAME)
# print("Matching chunks:", len(point_ids))
# print("Unique URLs:", len(unique_sources))

# if not point_ids:
#     print("No CodeWithHarry chunks found.")
# else:
#     confirmation = input(
#         "\nDelete these CodeWithHarry chunks? Type YES to confirm: "
#     )

#     if confirmation == "YES":
#         deleted_count = 0

#         for i in range(0, len(point_ids), 100):
#             batch = point_ids[i:i + 100]

#             client.delete(
#                 collection_name=COLLECTION_NAME,
#                 points_selector=models.PointIdsList(points=batch),
#                 wait=True
#             )

#             deleted_count += len(batch)

#         print("Deletion completed.")
#         print("Deleted chunks:", deleted_count)
#     else:
#         print("Deletion cancelled.")
