# Python API

The Python API is every public class and function of ag-ui-kit, from their docstrings. The [Guides](https://jaehyeon.me/ag-ui-kit/latest/guides/index.md) show how the parts work together.

______________________________________________________________________

## Pages

| Page                                                                                         | What it holds                                               | Import from                              |
| -------------------------------------------------------------------------------------------- | ----------------------------------------------------------- | ---------------------------------------- |
| [Client Classes](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/index.md)         | the conversation with an agent, its options, and the errors | `ag_ui_kit`                              |
| [Chat Items](https://jaehyeon.me/ag-ui-kit/latest/reference/api/items/index.md)              | the entries of a chat, such as a message or a tool call     | `ag_ui_kit.client.items`                 |
| [Card and Widget Classes](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/index.md) | the card, and each widget with its fields                   | `ag_ui_kit`                              |
| [Channel Classes](https://jaehyeon.me/ag-ui-kit/latest/reference/api/channels/index.md)      | the interface that a channel implements                     | `ag_ui_kit`                              |
| [Web Functions](https://jaehyeon.me/ag-ui-kit/latest/reference/api/web/index.md)             | the chat in a browser, with its theme and brand             | `ag_ui_kit.web`                          |
| [Terminal Functions](https://jaehyeon.me/ag-ui-kit/latest/reference/api/terminal/index.md)   | the chat in a terminal                                      | `ag_ui_kit.terminal`                     |
| [Scripted Agents](https://jaehyeon.me/ag-ui-kit/latest/reference/api/scripted/index.md)      | an agent without a model, for tests                         | `ag_ui_kit`, `ag_ui_kit.client.scripted` |

______________________________________________________________________

## Errors to Catch

Every error that ag-ui-kit raises on purpose is an `AgUiKitError`. A wrong value of an option raises a `ValueError` or a `TypeError` of Python.

| Error                                                                                                         | When it is raised                                                          |
| ------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------------- |
| [`AgentError`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.AgentError)               | the agent cannot be reached, or it refused the run                         |
| [`StreamError`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.StreamError)             | the stream of the agent breaks a rule of AG-UI                             |
| [`ChatBusyError`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.ChatBusyError)         | a message or an answer came during a run, or while an approval was open    |
| [`StoreError`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.StoreError)               | the file of conversations cannot be used, or it has no such conversation   |
| [`NotSentError`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.NotSentError)           | the chat took nothing of what the user entered                             |
| [`AttachmentError`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.AttachmentError)     | a file cannot be sent. It is a `NotSentError`                              |
| [`PageError`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.PageError)                 | a page of the agent cannot be shown, or it asked for what it may not have  |
| [`MissingExtraError`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.MissingExtraError) | a module needs an extra that is not installed. It is also an `ImportError` |

______________________________________________________________________

## All Names

A name with a dot is in a module of that name, such as `web.run` in `ag_ui_kit.web`. The modules `items`, `inspector` and `scripted` are in `ag_ui_kit.client`.

| Name                                                                                                                                       | Page                    |
| ------------------------------------------------------------------------------------------------------------------------------------------ | ----------------------- |
| [`A2UI`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.A2UI)                                                        | Client Classes          |
| [`Actions`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Actions)                                                   | Card and Widget Classes |
| [`Agent`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.Agent)                                                      | Client Classes          |
| [`AgentError`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.AgentError)                                            | Client Classes          |
| [`AgUiKitError`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.AgUiKitError)                                        | Client Classes          |
| [`Alert`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Alert)                                                       | Card and Widget Classes |
| [`AppRequest`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.AppRequest)                                            | Client Classes          |
| [`Apps`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.Apps)                                                        | Client Classes          |
| [`Attachment`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.Attachment)                                            | Client Classes          |
| [`AttachmentError`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.AttachmentError)                                  | Client Classes          |
| [`Attachments`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.Attachments)                                          | Client Classes          |
| [`Audio`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Audio)                                                       | Card and Widget Classes |
| [`Badge`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Badge)                                                       | Card and Widget Classes |
| [`Badges`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Badges)                                                     | Card and Widget Classes |
| [`BarChart`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.BarChart)                                                 | Card and Widget Classes |
| [`Button`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Button)                                                     | Card and Widget Classes |
| [`Card`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Card)                                                         | Card and Widget Classes |
| [`Carousel`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.Carousel)                                                | Client Classes          |
| [`Catalog`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.Catalog)                                                  | Client Classes          |
| [`catalog_function`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.catalog_function)                                | Client Classes          |
| [`CatalogFunction`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.CatalogFunction)                                  | Client Classes          |
| [`Channel`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/channels/#ag_ui_kit.Channel)                                                | Channel Classes         |
| [`ChannelCapabilities`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/channels/#ag_ui_kit.ChannelCapabilities)                        | Channel Classes         |
| [`channels.Delivery`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/channels/#ag_ui_kit.channels.Delivery)                            | Channel Classes         |
| [`ChatBusyError`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.ChatBusyError)                                      | Client Classes          |
| [`ChatSession`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.ChatSession)                                          | Client Classes          |
| [`check_stream`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.check_stream)                                        | Client Classes          |
| [`Checkbox`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Checkbox)                                                 | Card and Widget Classes |
| [`Code`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Code)                                                         | Card and Widget Classes |
| [`Collapsible`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Collapsible)                                           | Card and Widget Classes |
| [`Columns`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Columns)                                                   | Card and Widget Classes |
| [`Command`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.Command)                                                  | Client Classes          |
| [`ComponentRegistry`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.ComponentRegistry)                              | Client Classes          |
| [`Conversation`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.Conversation)                                        | Client Classes          |
| [`ConversationStore`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.ConversationStore)                              | Client Classes          |
| [`CustomWidget`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.CustomWidget)                                         | Card and Widget Classes |
| [`DateInput`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.DateInput)                                               | Card and Widget Classes |
| [`Diagram`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Diagram)                                                   | Card and Widget Classes |
| [`DiagramEdge`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.DiagramEdge)                                           | Card and Widget Classes |
| [`DiagramNode`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.DiagramNode)                                           | Card and Widget Classes |
| [`Divider`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Divider)                                                   | Card and Widget Classes |
| [`Field`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Field)                                                       | Card and Widget Classes |
| [`Fields`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Fields)                                                     | Card and Widget Classes |
| [`frontend_tool`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.frontend_tool)                                      | Client Classes          |
| [`FrontendTool`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.FrontendTool)                                        | Client Classes          |
| [`Gallery`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Gallery)                                                   | Card and Widget Classes |
| [`GaugeChart`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.GaugeChart)                                             | Card and Widget Classes |
| [`Header`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Header)                                                     | Card and Widget Classes |
| [`HeatmapChart`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.HeatmapChart)                                         | Card and Widget Classes |
| [`HttpAgent`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.HttpAgent)                                              | Client Classes          |
| [`Image`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Image)                                                       | Card and Widget Classes |
| [`Input`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Input)                                                       | Card and Widget Classes |
| [`inspector.InspectedEvent`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.client.inspector.InspectedEvent)         | Client Classes          |
| [`inspector.InspectedRun`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.client.inspector.InspectedRun)             | Client Classes          |
| [`inspector.InspectedTool`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.client.inspector.InspectedTool)           | Client Classes          |
| [`inspector.Inspector`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.client.inspector.Inspector)                   | Client Classes          |
| [`Interaction`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/channels/#ag_ui_kit.Interaction)                                        | Channel Classes         |
| [`items.ActivityItem`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/items/#ag_ui_kit.client.items.ActivityItem)                      | Chat Items              |
| [`items.ApprovalItem`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/items/#ag_ui_kit.client.items.ApprovalItem)                      | Chat Items              |
| [`items.Item`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/items/#ag_ui_kit.client.items.Item)                                      | Chat Items              |
| [`items.MessageItem`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/items/#ag_ui_kit.client.items.MessageItem)                        | Chat Items              |
| [`items.NoticeItem`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/items/#ag_ui_kit.client.items.NoticeItem)                          | Chat Items              |
| [`items.ReasoningItem`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/items/#ag_ui_kit.client.items.ReasoningItem)                    | Chat Items              |
| [`items.StateItem`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/items/#ag_ui_kit.client.items.StateItem)                            | Chat Items              |
| [`items.SubagentItem`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/items/#ag_ui_kit.client.items.SubagentItem)                      | Chat Items              |
| [`items.ToolGroup`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/items/#ag_ui_kit.client.items.ToolGroup)                            | Chat Items              |
| [`items.ToolItem`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/items/#ag_ui_kit.client.items.ToolItem)                              | Chat Items              |
| [`items.WaitingMessage`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/items/#ag_ui_kit.client.items.WaitingMessage)                  | Chat Items              |
| [`Labels`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.Labels)                                                    | Client Classes          |
| [`Limit`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Limit)                                                       | Card and Widget Classes |
| [`LineChart`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.LineChart)                                               | Card and Widget Classes |
| [`Link`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Link)                                                         | Card and Widget Classes |
| [`Links`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Links)                                                       | Card and Widget Classes |
| [`Map`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Map)                                                           | Card and Widget Classes |
| [`Markdown`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Markdown)                                                 | Card and Widget Classes |
| [`Media`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.Media)                                                      | Client Classes          |
| [`Metric`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Metric)                                                     | Card and Widget Classes |
| [`Metrics`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Metrics)                                                   | Card and Widget Classes |
| [`MissingExtraError`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.MissingExtraError)                              | Client Classes          |
| [`NotSentError`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.NotSentError)                                        | Client Classes          |
| [`NumberInput`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.NumberInput)                                           | Card and Widget Classes |
| [`Option`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Option)                                                     | Card and Widget Classes |
| [`Page`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.Page)                                                        | Client Classes          |
| [`PageError`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.PageError)                                              | Client Classes          |
| [`PasswordInput`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.PasswordInput)                                       | Card and Widget Classes |
| [`Picture`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Picture)                                                   | Card and Widget Classes |
| [`PieChart`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.PieChart)                                                 | Card and Widget Classes |
| [`Place`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Place)                                                       | Card and Widget Classes |
| [`Point`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Point)                                                       | Card and Widget Classes |
| [`PointSeries`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.PointSeries)                                           | Card and Widget Classes |
| [`Progress`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Progress)                                                 | Card and Widget Classes |
| [`RadarChart`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.RadarChart)                                             | Card and Widget Classes |
| [`Rating`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Rating)                                                     | Card and Widget Classes |
| [`ScatterChart`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.ScatterChart)                                         | Card and Widget Classes |
| [`scripted.ask_approval`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/scripted/#ag_ui_kit.client.scripted.ask_approval)             | Scripted Agents         |
| [`scripted.call_frontend_tool`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/scripted/#ag_ui_kit.client.scripted.call_frontend_tool) | Scripted Agents         |
| [`scripted.call_tool`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/scripted/#ag_ui_kit.client.scripted.call_tool)                   | Scripted Agents         |
| [`scripted.delegate`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/scripted/#ag_ui_kit.client.scripted.delegate)                     | Scripted Agents         |
| [`scripted.fail`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/scripted/#ag_ui_kit.client.scripted.fail)                             | Scripted Agents         |
| [`scripted.finish_tool`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/scripted/#ag_ui_kit.client.scripted.finish_tool)               | Scripted Agents         |
| [`scripted.patch_state`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/scripted/#ag_ui_kit.client.scripted.patch_state)               | Scripted Agents         |
| [`scripted.report_usage`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/scripted/#ag_ui_kit.client.scripted.report_usage)             | Scripted Agents         |
| [`scripted.say`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/scripted/#ag_ui_kit.client.scripted.say)                               | Scripted Agents         |
| [`scripted.set_state`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/scripted/#ag_ui_kit.client.scripted.set_state)                   | Scripted Agents         |
| [`scripted.show_activity`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/scripted/#ag_ui_kit.client.scripted.show_activity)           | Scripted Agents         |
| [`scripted.think`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/scripted/#ag_ui_kit.client.scripted.think)                           | Scripted Agents         |
| [`ScriptedAgent`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/scripted/#ag_ui_kit.ScriptedAgent)                                    | Scripted Agents         |
| [`Section`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Section)                                                   | Card and Widget Classes |
| [`Select`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Select)                                                     | Card and Widget Classes |
| [`Series`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Series)                                                     | Card and Widget Classes |
| [`Slider`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Slider)                                                     | Card and Widget Classes |
| [`Store`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.Store)                                                      | Client Classes          |
| [`StoreError`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.StoreError)                                            | Client Classes          |
| [`StreamError`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.StreamError)                                          | Client Classes          |
| [`Tab`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Tab)                                                           | Card and Widget Classes |
| [`Table`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Table)                                                       | Card and Widget Classes |
| [`Tabs`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Tabs)                                                         | Card and Widget Classes |
| [`TagsInput`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.TagsInput)                                               | Card and Widget Classes |
| [`Task`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Task)                                                         | Card and Widget Classes |
| [`Tasks`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Tasks)                                                       | Card and Widget Classes |
| [`terminal.ChatApp`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/terminal/#ag_ui_kit.terminal.ChatApp)                              | Terminal Functions      |
| [`terminal.draw_card`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/terminal/#ag_ui_kit.terminal.draw_card)                          | Terminal Functions      |
| [`terminal.run`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/terminal/#ag_ui_kit.terminal.run)                                      | Terminal Functions      |
| [`terminal.TerminalChannel`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/terminal/#ag_ui_kit.terminal.TerminalChannel)              | Terminal Functions      |
| [`Text`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Text)                                                         | Card and Widget Classes |
| [`TimeInput`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.TimeInput)                                               | Card and Widget Classes |
| [`Timeline`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Timeline)                                                 | Card and Widget Classes |
| [`TimelineEvent`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.TimelineEvent)                                       | Card and Widget Classes |
| [`Tree`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Tree)                                                         | Card and Widget Classes |
| [`TreeNode`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.TreeNode)                                                 | Card and Widget Classes |
| [`Usage`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/client/#ag_ui_kit.Usage)                                                      | Client Classes          |
| [`validate_card`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.validate_card)                                       | Card and Widget Classes |
| [`Video`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/cards/#ag_ui_kit.Video)                                                       | Card and Widget Classes |
| [`web.Brand`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/web/#ag_ui_kit.web.Brand)                                                 | Web Functions           |
| [`web.chat`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/web/#ag_ui_kit.web.chat)                                                   | Web Functions           |
| [`web.Colors`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/web/#ag_ui_kit.web.Colors)                                               | Web Functions           |
| [`web.draw_card`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/web/#ag_ui_kit.web.draw_card)                                         | Web Functions           |
| [`web.draw_logo`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/web/#ag_ui_kit.web.draw_logo)                                         | Web Functions           |
| [`web.draw_mode_button`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/web/#ag_ui_kit.web.draw_mode_button)                           | Web Functions           |
| [`web.favicon`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/web/#ag_ui_kit.web.favicon)                                             | Web Functions           |
| [`web.Recording`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/web/#ag_ui_kit.web.Recording)                                         | Web Functions           |
| [`web.run`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/web/#ag_ui_kit.web.run)                                                     | Web Functions           |
| [`web.Theme`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/web/#ag_ui_kit.web.Theme)                                                 | Web Functions           |
| [`web.Voice`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/web/#ag_ui_kit.web.Voice)                                                 | Web Functions           |
| [`web.WebChannel`](https://jaehyeon.me/ag-ui-kit/latest/reference/api/web/#ag_ui_kit.web.WebChannel)                                       | Web Functions           |
