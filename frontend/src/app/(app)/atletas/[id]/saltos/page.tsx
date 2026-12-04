import { redirect } from "next/navigation";

type Props = { params: Promise<{ id: string }> };

export default async function RedirectAthleteSaltos({ params }: Props) {
  const { id } = await params;
  redirect(`/saltos?atleta=${id}`);
}
