interface DirectoryEntry {
  name: string;
  isDirectory(): boolean;
  isFile(): boolean;
}

interface FileSystem {
  existsSync(path: string): boolean;
  readFileSync(path: string, encoding: 'utf8'): string;
  readdirSync(path: string, options: { withFileTypes: true }): DirectoryEntry[];
}

interface NodeProcess {
  cwd(): string;
  getBuiltinModule(id: 'node:fs'): FileSystem;
}

const nodeProcess = (globalThis as unknown as { process: NodeProcess }).process;
const fs = nodeProcess.getBuiltinModule('node:fs');
const APP_FOLDER = `${nodeProcess.cwd().replace(/\\/g, '/')}/src/app`;
const COMPONENT_SUFFIX = '.component.ts';

interface ComponentFile {
  folder: string;
  base: string;
  source: string;
}

function componentFiles(folder: string): ComponentFile[] {
  return fs.readdirSync(folder, { withFileTypes: true }).flatMap((entry) => {
    const path = `${folder}/${entry.name}`;
    if (entry.isDirectory()) {
      return componentFiles(path);
    }
    if (!entry.isFile() || !entry.name.endsWith(COMPONENT_SUFFIX)) {
      return [];
    }
    const base = entry.name.slice(0, -'.ts'.length);
    return [{ folder, base, source: fs.readFileSync(path, 'utf8') }];
  });
}

function quoted(source: string, property: string): string[] {
  const pattern = new RegExp(`\\b${property}\\s*:\\s*['"\`]([^'"\`]+)['"\`]`, 'g');
  return [...source.matchAll(pattern)].map((match) => match[1]);
}

function componentConventionProblems(folder: string): string[] {
  return componentFiles(folder).flatMap(({ folder: directory, base, source }) => {
    const name = `${directory.slice(folder.length + 1)}/${base}.ts`;
    const problems: string[] = [];
    for (const extension of ['html', 'scss']) {
      if (!fs.existsSync(`${directory}/${base}.${extension}`)) {
        problems.push(`${name}: missing ${base}.${extension}`);
      }
    }
    if (/\btemplate\s*:/.test(source)) {
      problems.push(`${name}: uses an inline template`);
    }
    if (/\bstyles\s*:/.test(source)) {
      problems.push(`${name}: uses inline styles`);
    }
    if (/\bstyleUrls\s*:/.test(source)) {
      problems.push(`${name}: uses styleUrls instead of styleUrl`);
    }
    const templates = quoted(source, 'templateUrl');
    if (templates.length !== 1 || templates[0] !== `./${base}.html`) {
      problems.push(`${name}: templateUrl must be ./${base}.html`);
    }
    const styles = quoted(source, 'styleUrl');
    if (styles.length !== 1 || styles[0] !== `./${base}.scss`) {
      problems.push(`${name}: styleUrl must be ./${base}.scss`);
    }
    return problems;
  });
}

describe('component files', () => {
  it('finds the components of the app', () => {
    expect(componentFiles(APP_FOLDER).length).toBeGreaterThanOrEqual(52);
  });

  it('keep the template and the styles in files with the same name', () => {
    expect(componentConventionProblems(APP_FOLDER)).toEqual([]);
  });
});
