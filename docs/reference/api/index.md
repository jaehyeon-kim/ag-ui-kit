# Python API

The Python API is every public class and function of ag-ui-kit, from their docstrings. The [Guides](../../guides/index.md) show how the parts work together.

---

## Pages

| Page | What it holds | Import from |
|---|---|---|
| [Client Classes](client.md) | the conversation with an agent, its options, and the errors | `ag_ui_kit` |
| [Chat Items](items.md) | the entries of a chat, such as a message or a tool call | `ag_ui_kit.client.items` |
| [Card and Widget Classes](cards.md) | the card, and each widget with its fields | `ag_ui_kit` |
| [Channel Classes](channels.md) | the interface that a channel implements | `ag_ui_kit` |
| [Web Functions](web.md) | the chat in a browser, with its theme and brand | `ag_ui_kit.web` |
| [Terminal Functions](terminal.md) | the chat in a terminal | `ag_ui_kit.terminal` |
| [Scripted Agents](scripted.md) | an agent without a model, for tests | `ag_ui_kit`, `ag_ui_kit.client.scripted` |

---

## Errors to Catch

Every error that ag-ui-kit raises on purpose is an `AgUiKitError`. A wrong value of an option raises a `ValueError` or a `TypeError` of Python.

| Error | When it is raised |
|---|---|
| [`AgentError`](client.md#ag_ui_kit.AgentError) | the agent cannot be reached, or it refused the run |
| [`StreamError`](client.md#ag_ui_kit.StreamError) | the stream of the agent breaks a rule of AG-UI |
| [`ChatBusyError`](client.md#ag_ui_kit.ChatBusyError) | a message or an answer came during a run, or while an approval was open |
| [`StoreError`](client.md#ag_ui_kit.StoreError) | the file of conversations cannot be used, or it has no such conversation |
| [`NotSentError`](client.md#ag_ui_kit.NotSentError) | the chat took nothing of what the user entered |
| [`AttachmentError`](client.md#ag_ui_kit.AttachmentError) | a file cannot be sent. It is a `NotSentError` |
| [`PageError`](client.md#ag_ui_kit.PageError) | a page of the agent cannot be shown, or it asked for what it may not have |
| [`MissingExtraError`](client.md#ag_ui_kit.MissingExtraError) | a module needs an extra that is not installed. It is also an `ImportError` |

---

## All Names

A name with a dot is in a module of that name, such as `web.run` in `ag_ui_kit.web`. The modules `items`, `inspector` and `scripted` are in `ag_ui_kit.client`.

| Name | Page |
|---|---|
| [`A2UI`](client.md#ag_ui_kit.A2UI) | Client Classes |
| [`Actions`](cards.md#ag_ui_kit.Actions) | Card and Widget Classes |
| [`Agent`](client.md#ag_ui_kit.Agent) | Client Classes |
| [`AgentError`](client.md#ag_ui_kit.AgentError) | Client Classes |
| [`AgUiKitError`](client.md#ag_ui_kit.AgUiKitError) | Client Classes |
| [`Alert`](cards.md#ag_ui_kit.Alert) | Card and Widget Classes |
| [`AppRequest`](client.md#ag_ui_kit.AppRequest) | Client Classes |
| [`Apps`](client.md#ag_ui_kit.Apps) | Client Classes |
| [`Attachment`](client.md#ag_ui_kit.Attachment) | Client Classes |
| [`AttachmentError`](client.md#ag_ui_kit.AttachmentError) | Client Classes |
| [`Attachments`](client.md#ag_ui_kit.Attachments) | Client Classes |
| [`Audio`](cards.md#ag_ui_kit.Audio) | Card and Widget Classes |
| [`Badge`](cards.md#ag_ui_kit.Badge) | Card and Widget Classes |
| [`Badges`](cards.md#ag_ui_kit.Badges) | Card and Widget Classes |
| [`BarChart`](cards.md#ag_ui_kit.BarChart) | Card and Widget Classes |
| [`Button`](cards.md#ag_ui_kit.Button) | Card and Widget Classes |
| [`Card`](cards.md#ag_ui_kit.Card) | Card and Widget Classes |
| [`Carousel`](client.md#ag_ui_kit.Carousel) | Client Classes |
| [`Catalog`](client.md#ag_ui_kit.Catalog) | Client Classes |
| [`catalog_function`](client.md#ag_ui_kit.catalog_function) | Client Classes |
| [`CatalogFunction`](client.md#ag_ui_kit.CatalogFunction) | Client Classes |
| [`Channel`](channels.md#ag_ui_kit.Channel) | Channel Classes |
| [`ChannelCapabilities`](channels.md#ag_ui_kit.ChannelCapabilities) | Channel Classes |
| [`channels.Delivery`](channels.md#ag_ui_kit.channels.Delivery) | Channel Classes |
| [`ChatBusyError`](client.md#ag_ui_kit.ChatBusyError) | Client Classes |
| [`ChatSession`](client.md#ag_ui_kit.ChatSession) | Client Classes |
| [`check_stream`](client.md#ag_ui_kit.check_stream) | Client Classes |
| [`Checkbox`](cards.md#ag_ui_kit.Checkbox) | Card and Widget Classes |
| [`Code`](cards.md#ag_ui_kit.Code) | Card and Widget Classes |
| [`Collapsible`](cards.md#ag_ui_kit.Collapsible) | Card and Widget Classes |
| [`Columns`](cards.md#ag_ui_kit.Columns) | Card and Widget Classes |
| [`Command`](client.md#ag_ui_kit.Command) | Client Classes |
| [`ComponentRegistry`](client.md#ag_ui_kit.ComponentRegistry) | Client Classes |
| [`Conversation`](client.md#ag_ui_kit.Conversation) | Client Classes |
| [`ConversationStore`](client.md#ag_ui_kit.ConversationStore) | Client Classes |
| [`CustomWidget`](cards.md#ag_ui_kit.CustomWidget) | Card and Widget Classes |
| [`DateInput`](cards.md#ag_ui_kit.DateInput) | Card and Widget Classes |
| [`Diagram`](cards.md#ag_ui_kit.Diagram) | Card and Widget Classes |
| [`DiagramEdge`](cards.md#ag_ui_kit.DiagramEdge) | Card and Widget Classes |
| [`DiagramNode`](cards.md#ag_ui_kit.DiagramNode) | Card and Widget Classes |
| [`Divider`](cards.md#ag_ui_kit.Divider) | Card and Widget Classes |
| [`Field`](cards.md#ag_ui_kit.Field) | Card and Widget Classes |
| [`Fields`](cards.md#ag_ui_kit.Fields) | Card and Widget Classes |
| [`frontend_tool`](client.md#ag_ui_kit.frontend_tool) | Client Classes |
| [`FrontendTool`](client.md#ag_ui_kit.FrontendTool) | Client Classes |
| [`Gallery`](cards.md#ag_ui_kit.Gallery) | Card and Widget Classes |
| [`GaugeChart`](cards.md#ag_ui_kit.GaugeChart) | Card and Widget Classes |
| [`Header`](cards.md#ag_ui_kit.Header) | Card and Widget Classes |
| [`HeatmapChart`](cards.md#ag_ui_kit.HeatmapChart) | Card and Widget Classes |
| [`HttpAgent`](client.md#ag_ui_kit.HttpAgent) | Client Classes |
| [`Image`](cards.md#ag_ui_kit.Image) | Card and Widget Classes |
| [`Input`](cards.md#ag_ui_kit.Input) | Card and Widget Classes |
| [`inspector.InspectedEvent`](client.md#ag_ui_kit.client.inspector.InspectedEvent) | Client Classes |
| [`inspector.InspectedRun`](client.md#ag_ui_kit.client.inspector.InspectedRun) | Client Classes |
| [`inspector.InspectedTool`](client.md#ag_ui_kit.client.inspector.InspectedTool) | Client Classes |
| [`inspector.Inspector`](client.md#ag_ui_kit.client.inspector.Inspector) | Client Classes |
| [`Interaction`](channels.md#ag_ui_kit.Interaction) | Channel Classes |
| [`items.ActivityItem`](items.md#ag_ui_kit.client.items.ActivityItem) | Chat Items |
| [`items.ApprovalItem`](items.md#ag_ui_kit.client.items.ApprovalItem) | Chat Items |
| [`items.Item`](items.md#ag_ui_kit.client.items.Item) | Chat Items |
| [`items.MessageItem`](items.md#ag_ui_kit.client.items.MessageItem) | Chat Items |
| [`items.NoticeItem`](items.md#ag_ui_kit.client.items.NoticeItem) | Chat Items |
| [`items.ReasoningItem`](items.md#ag_ui_kit.client.items.ReasoningItem) | Chat Items |
| [`items.StateItem`](items.md#ag_ui_kit.client.items.StateItem) | Chat Items |
| [`items.SubagentItem`](items.md#ag_ui_kit.client.items.SubagentItem) | Chat Items |
| [`items.ToolGroup`](items.md#ag_ui_kit.client.items.ToolGroup) | Chat Items |
| [`items.ToolItem`](items.md#ag_ui_kit.client.items.ToolItem) | Chat Items |
| [`items.WaitingMessage`](items.md#ag_ui_kit.client.items.WaitingMessage) | Chat Items |
| [`Labels`](client.md#ag_ui_kit.Labels) | Client Classes |
| [`Limit`](cards.md#ag_ui_kit.Limit) | Card and Widget Classes |
| [`LineChart`](cards.md#ag_ui_kit.LineChart) | Card and Widget Classes |
| [`Link`](cards.md#ag_ui_kit.Link) | Card and Widget Classes |
| [`Links`](cards.md#ag_ui_kit.Links) | Card and Widget Classes |
| [`Map`](cards.md#ag_ui_kit.Map) | Card and Widget Classes |
| [`Markdown`](cards.md#ag_ui_kit.Markdown) | Card and Widget Classes |
| [`Media`](client.md#ag_ui_kit.Media) | Client Classes |
| [`Metric`](cards.md#ag_ui_kit.Metric) | Card and Widget Classes |
| [`Metrics`](cards.md#ag_ui_kit.Metrics) | Card and Widget Classes |
| [`MissingExtraError`](client.md#ag_ui_kit.MissingExtraError) | Client Classes |
| [`NotSentError`](client.md#ag_ui_kit.NotSentError) | Client Classes |
| [`NumberInput`](cards.md#ag_ui_kit.NumberInput) | Card and Widget Classes |
| [`Option`](cards.md#ag_ui_kit.Option) | Card and Widget Classes |
| [`Page`](client.md#ag_ui_kit.Page) | Client Classes |
| [`PageError`](client.md#ag_ui_kit.PageError) | Client Classes |
| [`PasswordInput`](cards.md#ag_ui_kit.PasswordInput) | Card and Widget Classes |
| [`Picture`](cards.md#ag_ui_kit.Picture) | Card and Widget Classes |
| [`PieChart`](cards.md#ag_ui_kit.PieChart) | Card and Widget Classes |
| [`Place`](cards.md#ag_ui_kit.Place) | Card and Widget Classes |
| [`Point`](cards.md#ag_ui_kit.Point) | Card and Widget Classes |
| [`PointSeries`](cards.md#ag_ui_kit.PointSeries) | Card and Widget Classes |
| [`Progress`](cards.md#ag_ui_kit.Progress) | Card and Widget Classes |
| [`RadarChart`](cards.md#ag_ui_kit.RadarChart) | Card and Widget Classes |
| [`Rating`](cards.md#ag_ui_kit.Rating) | Card and Widget Classes |
| [`ScatterChart`](cards.md#ag_ui_kit.ScatterChart) | Card and Widget Classes |
| [`scripted.ask_approval`](scripted.md#ag_ui_kit.client.scripted.ask_approval) | Scripted Agents |
| [`scripted.call_frontend_tool`](scripted.md#ag_ui_kit.client.scripted.call_frontend_tool) | Scripted Agents |
| [`scripted.call_tool`](scripted.md#ag_ui_kit.client.scripted.call_tool) | Scripted Agents |
| [`scripted.delegate`](scripted.md#ag_ui_kit.client.scripted.delegate) | Scripted Agents |
| [`scripted.fail`](scripted.md#ag_ui_kit.client.scripted.fail) | Scripted Agents |
| [`scripted.finish_tool`](scripted.md#ag_ui_kit.client.scripted.finish_tool) | Scripted Agents |
| [`scripted.patch_state`](scripted.md#ag_ui_kit.client.scripted.patch_state) | Scripted Agents |
| [`scripted.report_usage`](scripted.md#ag_ui_kit.client.scripted.report_usage) | Scripted Agents |
| [`scripted.say`](scripted.md#ag_ui_kit.client.scripted.say) | Scripted Agents |
| [`scripted.set_state`](scripted.md#ag_ui_kit.client.scripted.set_state) | Scripted Agents |
| [`scripted.show_activity`](scripted.md#ag_ui_kit.client.scripted.show_activity) | Scripted Agents |
| [`scripted.think`](scripted.md#ag_ui_kit.client.scripted.think) | Scripted Agents |
| [`ScriptedAgent`](scripted.md#ag_ui_kit.ScriptedAgent) | Scripted Agents |
| [`Section`](cards.md#ag_ui_kit.Section) | Card and Widget Classes |
| [`Select`](cards.md#ag_ui_kit.Select) | Card and Widget Classes |
| [`Series`](cards.md#ag_ui_kit.Series) | Card and Widget Classes |
| [`Slider`](cards.md#ag_ui_kit.Slider) | Card and Widget Classes |
| [`Store`](client.md#ag_ui_kit.Store) | Client Classes |
| [`StoreError`](client.md#ag_ui_kit.StoreError) | Client Classes |
| [`StreamError`](client.md#ag_ui_kit.StreamError) | Client Classes |
| [`Tab`](cards.md#ag_ui_kit.Tab) | Card and Widget Classes |
| [`Table`](cards.md#ag_ui_kit.Table) | Card and Widget Classes |
| [`Tabs`](cards.md#ag_ui_kit.Tabs) | Card and Widget Classes |
| [`TagsInput`](cards.md#ag_ui_kit.TagsInput) | Card and Widget Classes |
| [`Task`](cards.md#ag_ui_kit.Task) | Card and Widget Classes |
| [`Tasks`](cards.md#ag_ui_kit.Tasks) | Card and Widget Classes |
| [`terminal.ChatApp`](terminal.md#ag_ui_kit.terminal.ChatApp) | Terminal Functions |
| [`terminal.draw_card`](terminal.md#ag_ui_kit.terminal.draw_card) | Terminal Functions |
| [`terminal.run`](terminal.md#ag_ui_kit.terminal.run) | Terminal Functions |
| [`terminal.TerminalChannel`](terminal.md#ag_ui_kit.terminal.TerminalChannel) | Terminal Functions |
| [`Text`](cards.md#ag_ui_kit.Text) | Card and Widget Classes |
| [`TimeInput`](cards.md#ag_ui_kit.TimeInput) | Card and Widget Classes |
| [`Timeline`](cards.md#ag_ui_kit.Timeline) | Card and Widget Classes |
| [`TimelineEvent`](cards.md#ag_ui_kit.TimelineEvent) | Card and Widget Classes |
| [`Tree`](cards.md#ag_ui_kit.Tree) | Card and Widget Classes |
| [`TreeNode`](cards.md#ag_ui_kit.TreeNode) | Card and Widget Classes |
| [`Usage`](client.md#ag_ui_kit.Usage) | Client Classes |
| [`validate_card`](cards.md#ag_ui_kit.validate_card) | Card and Widget Classes |
| [`Video`](cards.md#ag_ui_kit.Video) | Card and Widget Classes |
| [`web.Brand`](web.md#ag_ui_kit.web.Brand) | Web Functions |
| [`web.chat`](web.md#ag_ui_kit.web.chat) | Web Functions |
| [`web.Colors`](web.md#ag_ui_kit.web.Colors) | Web Functions |
| [`web.draw_card`](web.md#ag_ui_kit.web.draw_card) | Web Functions |
| [`web.draw_logo`](web.md#ag_ui_kit.web.draw_logo) | Web Functions |
| [`web.draw_mode_button`](web.md#ag_ui_kit.web.draw_mode_button) | Web Functions |
| [`web.favicon`](web.md#ag_ui_kit.web.favicon) | Web Functions |
| [`web.Recording`](web.md#ag_ui_kit.web.Recording) | Web Functions |
| [`web.run`](web.md#ag_ui_kit.web.run) | Web Functions |
| [`web.Theme`](web.md#ag_ui_kit.web.Theme) | Web Functions |
| [`web.Voice`](web.md#ag_ui_kit.web.Voice) | Web Functions |
| [`web.WebChannel`](web.md#ag_ui_kit.web.WebChannel) | Web Functions |
