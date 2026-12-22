export type IconName='grid'|'book'|'record'|'chevron'|'arrow'|'search'|'filter'|'file'|'external'|'download'|'close'|'check'|'alert'|'plus'|'info'|'swap'|'chevronDown';
const paths:Record<IconName,string>={
 grid:'M3 4h7v6H3z M14 4h7v6h-7z M3 14h7v6H3z M14 14h7v6h-7z',
 book:'M12 5C8 3 5 3 2 4v15c4-1 7-1 10 1 3-2 6-2 10-1V4c-3-1-6-1-10 1z M12 5v15',
 record:'M6 3h9l4 4v14H6z M14 3v5h5 M9 12h7 M9 16h7',
 chevron:'m9 5 7 7-7 7',arrow:'M4 12h15 M13 6l6 6-6 6',search:'M10.5 3a7.5 7.5 0 1 0 0 15 7.5 7.5 0 0 0 0-15 M16 16l5 5',
 filter:'M3 6h18 M7 12h10 M10 18h4',file:'M5 3h9l5 5v13H5z M14 3v6h5 M8 13h8 M8 17h6',external:'M14 3h7v7 M21 3l-11 11 M10 5H4v15h15v-6',
 download:'M12 3v12 m-5-5 5 5 5-5 M4 16v5h16v-5',close:'M6 6l12 12 M6 18 18 6',check:'m5 12 4 4L20 5',alert:'M12 3 2 21h20L12 3z M12 9v5 M12 17v.2',
 plus:'M12 5v14 M5 12h14',info:'M12 22a10 10 0 1 0 0-20 10 10 0 0 0 0 20 M12 11v6 M12 7v.2',swap:'M3 7h17 m-4-4 4 4-4 4 M21 17H4 m4-4-4 4 4 4',chevronDown:'m6 9 6 6 6-6'};
export function Icon({name,size=18}:{name:IconName;size?:number}){return <svg aria-hidden="true" width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.55" strokeLinecap="round" strokeLinejoin="round"><path d={paths[name]}/></svg>}
