import React, { useEffect } from 'react';
import { useProjectStore, ProjectFile } from '../../stores/projectStore';

const ProjectExplorer: React.FC = () => {
  const { files, activeFileId, toggleFolder, setActiveFile, loadSampleProject, projectName } = useProjectStore();

  useEffect(() => {
    if (files.length === 0) {
      loadSampleProject();
    }
  }, []);

  return (
    <div className="flex flex-col h-full bg-ctp-crust select-none">
      {/* Header */}
      <div className="flex items-center justify-between px-3 py-2 border-b border-ctp-surface0">
        <span className="text-xs font-semibold text-ctp-subtext1 uppercase tracking-wider">Explorer</span>
        <button className="p-0.5 rounded hover:bg-ctp-surface0 text-ctp-overlay0 hover:text-ctp-text transition-colors">
          <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.5">
            <path d="M8 3V13M3 8H13" />
          </svg>
        </button>
      </div>
      {/* Project name */}
      <div className="flex items-center gap-2 px-3 py-1.5 bg-ctp-mantle border-b border-ctp-surface0">
        <svg width="12" height="12" viewBox="0 0 16 16" fill="currentColor" className="text-ctp-blue shrink-0">
          <path d="M2 3C2 2.4 2.4 2 3 2H7L9 4H13C13.6 4 14 4.4 14 5V13C14 13.6 13.6 14 13 14H3C2.4 14 2 13.6 2 13V3Z" />
        </svg>
        <span className="text-xs font-medium text-ctp-text truncate">{projectName}</span>
      </div>
      {/* File tree */}
      <div className="flex-1 overflow-y-auto py-1">
        {files.map((file) => (
          <FileTreeNode
            key={file.id}
            file={file}
            depth={0}
            activeFileId={activeFileId}
            onToggle={toggleFolder}
            onSelect={setActiveFile}
          />
        ))}
      </div>
    </div>
  );
};

interface FileTreeNodeProps {
  file: ProjectFile;
  depth: number;
  activeFileId: string | null;
  onToggle: (id: string) => void;
  onSelect: (id: string) => void;
}

const FileTreeNode: React.FC<FileTreeNodeProps> = ({ file, depth, activeFileId, onToggle, onSelect }) => {
  const isFolder = file.type === 'folder';
  const isActive = file.id === activeFileId;
  const indent = depth * 16 + 8;

  const handleClick = () => {
    if (isFolder) {
      onToggle(file.id);
    } else {
      onSelect(file.id);
    }
  };

  return (
    <>
      <div
        onClick={handleClick}
        className={`flex items-center gap-1.5 py-0.5 pr-2 cursor-pointer text-xs transition-colors
          ${isActive ? 'bg-ctp-surface0 text-ctp-text' : 'text-ctp-subtext0 hover:bg-ctp-surface0/50 hover:text-ctp-text'}
        `}
        style={{ paddingLeft: indent }}
      >
        {/* Expand/collapse arrow for folders */}
        {isFolder ? (
          <svg
            width="10" height="10" viewBox="0 0 10 10" fill="currentColor"
            className={`shrink-0 transition-transform ${file.expanded ? 'rotate-90' : ''}`}
          >
            <path d="M3 1L8 5L3 9V1Z" />
          </svg>
        ) : (
          <span className="w-[10px] shrink-0" />
        )}
        {/* Icon */}
        <FileIcon type={file.type} />
        {/* Name */}
        <span className="truncate">{file.name}</span>
        {/* Modified indicator */}
        {file.modified && (
          <span className="ml-auto w-2 h-2 rounded-full bg-ctp-peach shrink-0" />
        )}
      </div>
      {/* Children */}
      {isFolder && file.expanded && file.children?.map((child) => (
        <FileTreeNode
          key={child.id}
          file={child}
          depth={depth + 1}
          activeFileId={activeFileId}
          onToggle={onToggle}
          onSelect={onSelect}
        />
      ))}
    </>
  );
};

const FileIcon: React.FC<{ type: ProjectFile['type'] }> = ({ type }) => {
  const colors: Record<string, string> = {
    folder: 'text-ctp-blue',
    schematic: 'text-ctp-green',
    symbol: 'text-ctp-mauve',
    simulation: 'text-ctp-peach',
    netlist: 'text-ctp-yellow',
    waveform: 'text-ctp-teal',
  };

  return (
    <svg width="12" height="12" viewBox="0 0 16 16" fill="currentColor" className={`shrink-0 ${colors[type] || 'text-ctp-overlay0'}`}>
      {type === 'folder' ? (
        <path d="M2 3C2 2.4 2.4 2 3 2H7L9 4H13C13.6 4 14 4.4 14 5V13C14 13.6 13.6 14 13 14H3C2.4 14 2 13.6 2 13V3Z" />
      ) : (
        <path d="M4 1H10L13 4V14C13 14.6 12.6 15 12 15H4C3.4 15 3 14.6 3 14V2C3 1.4 3.4 1 4 1Z" />
      )}
    </svg>
  );
};

export default ProjectExplorer;
