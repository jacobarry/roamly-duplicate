import { useSortable } from '@dnd-kit/sortable';
import { CSS } from '@dnd-kit/utilities';

export function SortableItem({ id, type }) {
  const {
    attributes,
    listeners,
    setNodeRef,
    transform,
    transition,
  } = useSortable({ id });

  const style = {
    transform: CSS.Transform.toString(transform),
    transition,
  };

  const labelMap = {
    about: "About",
    guides: "Guides",
    reviews: "Reviews",
    photos: "Photos",
    shop: "Shop",
    tip_jar: "Tip Jar",
    video_intro: "Video Intro",
    testimonials: "Testimonials"
  };

  return (
    <div
      ref={setNodeRef}
      style={style}
      {...attributes}
      {...listeners}
      className="p-4 bg-white border rounded shadow-sm cursor-move"
    >
      🧱 {labelMap[type] || type}
    </div>
  );
}
