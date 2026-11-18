import type { Metadata } from 'next';
import QualificationTopics from '@/components/QualificationTopics';
export const metadata: Metadata = { alternates: { canonical: '/ial/s1/topics' }, title: 'IAL Statistics 1 Topics | Pixel Progress', description: 'Choose an Edexcel International A Level Statistics 1 topic and practise past paper questions.' };
export default function IALS1Topics() { return <QualificationTopics qualification="wst01" />; }
