import Card from "../../components/ui/Card";

interface SummaryCardProps {
  title: string;
  value: string;
  subtitle?: string;
}

function SummaryCard({
  title,
  value,
  subtitle,
}: SummaryCardProps) 

{
    return (
  <Card>
    <p className="text-sm text-slate-500">
      {title}
    </p>

    <h2 className="mt-2 text-3xl font-bold">
      {value}
    </h2>

    {subtitle && (
      <p className="mt-3 text-sm text-slate-400">
        {subtitle}
      </p>
    )}
  </Card>
);
}

export default SummaryCard;