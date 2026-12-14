// Scored Pi and Codex parent replies only. Analysts return free-form text.
export const PARENT_OUTPUT_SCHEMA = {
  type:'object',
  properties:{prediction:{type:'boolean'}},
  required:['prediction'],
  additionalProperties:false,
};

const FENCED_JSON = /^```(?:json)?[ \t]*\r?\n([\s\S]*?)\r?\n```$/i;

export function parseParentDecision(text, stage = () => {}) {
  stage('json-parse');
  const trimmed = text.trim();
  const source = FENCED_JSON.exec(trimmed)?.[1].trim() ?? trimmed;
  let value;
  try {
    value = JSON.parse(source);
  } catch {
    throw new SyntaxError('Invalid final JSON');
  }
  stage('output-keys');
  // JSON.parse keeps only the last occurrence of a repeated key. In this
  // one-Boolean contract no legal key or value can contain a comma, and
  // every extra member requires one, even if its name uses Unicode escapes.
  if (source.includes(',') || !value || typeof value !== 'object' ||
      Array.isArray(value) || !Object.hasOwn(value, 'prediction')) {
    throw new SyntaxError('Expected one prediction field');
  }
  stage('prediction-type');
  if (typeof value.prediction !== 'boolean') throw new SyntaxError('Expected a Boolean prediction');
  return value;
}
