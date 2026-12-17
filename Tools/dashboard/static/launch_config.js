const button = document.querySelector('#open-launch-config');
const dialog = document.querySelector('#launch-config');
const form = dialog.querySelector('form');
const agent = form.elements.agent_source;
const status = dialog.querySelector('[role="status"]');
const save = form.querySelector('[type="submit"]');
let choices = {};
let mostAdvanced = {};

const FIELDS = [
  {key: 'default_model', select: form.elements.default_model, custom: form.elements.custom_model},
  {key: 'smallest_model', select: form.elements.smallest_model, custom: form.elements.custom_smallest_model},
  {key: 'frontier_model', select: form.elements.frontier_model, custom: form.elements.custom_frontier_model,
    automaticLabel: () => mostAdvanced[agent.value] ? `Automatic (uses ${mostAdvanced[agent.value]})` : 'Automatic'},
];

function showCustom(field) {
  field.custom.parentElement.hidden = field.select.value !== 'custom';
  field.custom.required = !field.custom.parentElement.hidden;
}

function showModels(field, savedModel) {
  const presets = choices[agent.value] || [];
  field.select.replaceChildren(new Option(field.automaticLabel ? field.automaticLabel() : 'Automatic', ''));
  for (const preset of presets) field.select.add(new Option(preset, 'preset:' + preset));
  if (agent.value !== 'auto') field.select.add(new Option('Custom model ID', 'custom'));
  field.select.disabled = agent.value === 'auto';
  field.select.value = !savedModel ? '' : presets.includes(savedModel) ? 'preset:' + savedModel : 'custom';
  field.custom.value = field.select.value === 'custom' ? savedModel : '';
  showCustom(field);
}

function showAllModels(config) {
  for (const field of FIELDS) showModels(field, config ? config[field.key] : null);
}

function fieldValue(field) {
  return field.select.value === 'custom' ? field.custom.value.trim() : field.select.value.slice(7) || null;
}

agent.addEventListener('change', () => showAllModels(null));
for (const field of FIELDS) field.select.addEventListener('change', () => showCustom(field));
dialog.querySelector('[data-close]').addEventListener('click', () => dialog.close());

button.addEventListener('click', async () => {
  button.disabled = true;
  status.textContent = 'Loading…';
  save.disabled = agent.disabled = true;
  for (const field of FIELDS) {
    field.select.disabled = true;
    field.custom.parentElement.hidden = true;
  }
  dialog.showModal();
  try {
    const response = await fetch('/api/config', {cache: 'no-store'});
    const data = await response.json();
    if (!response.ok) throw new Error(data.error);
    choices = data.model_choices;
    mostAdvanced = data.most_advanced_model || {};
    agent.value = data.config.agent_source;
    showAllModels(data.config);
    status.textContent = data.warning || '';
    save.disabled = agent.disabled = false;
    if (dialog.open) agent.focus();
  } catch (error) {
    status.textContent = 'Could not load settings. ' + error.message;
  } finally {
    button.disabled = false;
    if (!dialog.open) button.focus();
  }
});

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  save.disabled = agent.disabled = true;
  for (const field of FIELDS) {
    field.select.disabled = true;
    field.custom.disabled = true;
  }
  button.disabled = true;
  status.textContent = 'Saving…';
  try {
    const body = {agent_source: agent.value};
    for (const field of FIELDS) body[field.key] = fieldValue(field);
    const response = await fetch('/api/config', {
      method: 'POST',
      headers: {'Content-Type': 'application/json'},
      body: JSON.stringify(body)
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.error);
    dialog.close();
  } catch (error) {
    status.textContent = 'Could not save settings. ' + error.message;
  } finally {
    save.disabled = agent.disabled = false;
    for (const field of FIELDS) {
      field.custom.disabled = false;
      field.select.disabled = agent.value === 'auto';
    }
    button.disabled = false;
    if (!dialog.open) button.focus();
  }
});
