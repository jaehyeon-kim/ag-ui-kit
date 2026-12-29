# Python API

This page is built from the docstrings of ag-ui-kit. The [Guides](guides/index.md) show how the parts work together.

## Client

A conversation with an agent, without a user interface.

::: ag_ui_kit.ChatSession

::: ag_ui_kit.Agent

::: ag_ui_kit.HttpAgent

::: ag_ui_kit.ConversationStore

::: ag_ui_kit.Conversation

::: ag_ui_kit.Attachments

::: ag_ui_kit.Attachment

::: ag_ui_kit.A2UI

::: ag_ui_kit.Catalog

::: ag_ui_kit.Apps

::: ag_ui_kit.AppRequest

::: ag_ui_kit.Page

::: ag_ui_kit.Command

::: ag_ui_kit.Labels

::: ag_ui_kit.Media

::: ag_ui_kit.ComponentRegistry

::: ag_ui_kit.frontend_tool

::: ag_ui_kit.FrontendTool

::: ag_ui_kit.check_stream

::: ag_ui_kit.client.inspector.Inspector

::: ag_ui_kit.client.inspector.InspectedRun

::: ag_ui_kit.client.inspector.InspectedEvent

::: ag_ui_kit.client.inspector.InspectedTool

## Items

What `session.items` holds, and what the functions for an answer take.

::: ag_ui_kit.client.items.Item

::: ag_ui_kit.client.items.MessageItem

::: ag_ui_kit.client.items.ReasoningItem

::: ag_ui_kit.client.items.ToolItem

::: ag_ui_kit.client.items.SubagentItem

::: ag_ui_kit.client.items.StateItem

::: ag_ui_kit.client.items.ActivityItem

::: ag_ui_kit.client.items.ApprovalItem

::: ag_ui_kit.client.items.NoticeItem

::: ag_ui_kit.client.items.ToolGroup

::: ag_ui_kit.client.items.WaitingMessage

## Cards

[Widgets](widgets/index.md) shows each widget with its pictures and code.

::: ag_ui_kit.Card

::: ag_ui_kit.validate_card

::: ag_ui_kit.Actions

::: ag_ui_kit.Alert

::: ag_ui_kit.Audio

::: ag_ui_kit.Badge

::: ag_ui_kit.Badges

::: ag_ui_kit.BarChart
    options:
      inherited_members: true

::: ag_ui_kit.Button

::: ag_ui_kit.Checkbox
    options:
      inherited_members: true

::: ag_ui_kit.Code

::: ag_ui_kit.Collapsible

::: ag_ui_kit.Columns

::: ag_ui_kit.CustomWidget

::: ag_ui_kit.DateInput
    options:
      inherited_members: true

::: ag_ui_kit.Diagram

::: ag_ui_kit.DiagramEdge

::: ag_ui_kit.DiagramNode

::: ag_ui_kit.Divider

::: ag_ui_kit.Field

::: ag_ui_kit.Fields

::: ag_ui_kit.Gallery

::: ag_ui_kit.GaugeChart
    options:
      inherited_members: true

::: ag_ui_kit.Header

::: ag_ui_kit.HeatmapChart
    options:
      inherited_members: true

::: ag_ui_kit.Image
    options:
      inherited_members: true

::: ag_ui_kit.Input
    options:
      inherited_members: true

::: ag_ui_kit.Limit

::: ag_ui_kit.LineChart
    options:
      inherited_members: true

::: ag_ui_kit.Link

::: ag_ui_kit.Links

::: ag_ui_kit.Map

::: ag_ui_kit.Markdown

::: ag_ui_kit.Metric

::: ag_ui_kit.Metrics

::: ag_ui_kit.NumberInput
    options:
      inherited_members: true

::: ag_ui_kit.Option

::: ag_ui_kit.PasswordInput
    options:
      inherited_members: true

::: ag_ui_kit.Picture

::: ag_ui_kit.PieChart
    options:
      inherited_members: true

::: ag_ui_kit.Place

::: ag_ui_kit.Point

::: ag_ui_kit.PointSeries

::: ag_ui_kit.Progress

::: ag_ui_kit.RadarChart
    options:
      inherited_members: true

::: ag_ui_kit.Rating
    options:
      inherited_members: true

::: ag_ui_kit.ScatterChart
    options:
      inherited_members: true

::: ag_ui_kit.Section

::: ag_ui_kit.Select
    options:
      inherited_members: true

::: ag_ui_kit.Series

::: ag_ui_kit.Slider
    options:
      inherited_members: true

::: ag_ui_kit.Tab

::: ag_ui_kit.Table

::: ag_ui_kit.Tabs

::: ag_ui_kit.TagsInput
    options:
      inherited_members: true

::: ag_ui_kit.Task

::: ag_ui_kit.Tasks

::: ag_ui_kit.Text

::: ag_ui_kit.TimeInput
    options:
      inherited_members: true

::: ag_ui_kit.Timeline

::: ag_ui_kit.TimelineEvent

::: ag_ui_kit.Tree

::: ag_ui_kit.TreeNode

::: ag_ui_kit.Video

## Channels

The interface that every channel implements.

::: ag_ui_kit.Channel

::: ag_ui_kit.ChannelCapabilities

::: ag_ui_kit.Interaction

::: ag_ui_kit.channels.Delivery

## Web

Needs the extra `web`.

::: ag_ui_kit.web.run

::: ag_ui_kit.web.chat

::: ag_ui_kit.web.Theme

::: ag_ui_kit.web.Colors

::: ag_ui_kit.web.Brand

::: ag_ui_kit.web.Voice

::: ag_ui_kit.web.Recording

::: ag_ui_kit.web.WebChannel

::: ag_ui_kit.web.draw_card

## Terminal

Needs the extra `terminal`.

::: ag_ui_kit.terminal.run

::: ag_ui_kit.terminal.ChatApp

::: ag_ui_kit.terminal.TerminalChannel

::: ag_ui_kit.terminal.draw_card

## Scripted Agents

The steps of a `ScriptedAgent`, for tests.

::: ag_ui_kit.ScriptedAgent

::: ag_ui_kit.client.scripted.say

::: ag_ui_kit.client.scripted.think

::: ag_ui_kit.client.scripted.call_tool

::: ag_ui_kit.client.scripted.finish_tool

::: ag_ui_kit.client.scripted.call_frontend_tool

::: ag_ui_kit.client.scripted.ask_approval

::: ag_ui_kit.client.scripted.set_state

::: ag_ui_kit.client.scripted.patch_state

::: ag_ui_kit.client.scripted.show_activity

::: ag_ui_kit.client.scripted.delegate

::: ag_ui_kit.client.scripted.fail

## Errors

::: ag_ui_kit.AgUiKitError

::: ag_ui_kit.AgentError

::: ag_ui_kit.StreamError

::: ag_ui_kit.ChatBusyError

::: ag_ui_kit.StoreError

::: ag_ui_kit.NotSentError

::: ag_ui_kit.AttachmentError

::: ag_ui_kit.PageError

::: ag_ui_kit.MissingExtraError
