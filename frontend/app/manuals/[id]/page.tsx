import { ManualWorkspace } from "@/components/manual/ManualWorkspace";

export default function ManualPage({ params }: { params: { id: string } }) {
  const id = Number(params.id);
  if (!Number.isInteger(id) || id <= 0) {
    return <p className="py-10 text-center text-sm text-red-600">无效的说明书 ID</p>;
  }
  return <ManualWorkspace manualId={id} />;
}
